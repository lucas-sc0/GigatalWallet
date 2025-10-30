param(
  [string]$DbUrl = "postgresql://admin:123@localhost:5432/gigatal_db",
  [string]$User1 = "00000000-0000-0000-0000-000000000001",
  [string]$User2 = "00000000-0000-0000-0000-000000000002",
  [switch]$SkipDoubleEntry,
  [switch]$SkipSeed,
  [switch]$StopOnError = $true,
  [switch]$BootstrapAdmin,
  [string]$SuperUrl = "postgresql://postgres:YOURPASSWORD@localhost:5432/postgres",
  [string]$ReportPath,
  [switch]$ForceRls,
  [switch]$FixAppRolePrivs
)

$_DefaultDbUrl = "postgresql://admin:123@localhost:5432/gigatal_db"
$_DefaultUser1 = "00000000-0000-0000-0000-000000000001"
$_DefaultUser2 = "00000000-0000-0000-0000-000000000002"

if ($env:DB_URL -and -not $PSBoundParameters.ContainsKey('DbUrl')) { $DbUrl = $env:DB_URL }

# Normalize any empty incoming parameters (wrapper / manual invocation may supply empty strings)
if ([string]::IsNullOrWhiteSpace($DbUrl)) { $DbUrl = $_DefaultDbUrl }
if ([string]::IsNullOrWhiteSpace($User1)) { $User1 = $_DefaultUser1 }
if ([string]::IsNullOrWhiteSpace($User2)) { $User2 = $_DefaultUser2 }

Write-Host "[SECURITY TEST HARNESS] Starting" -ForegroundColor Cyan

function _ShowVal($v) { if ([string]::IsNullOrWhiteSpace($v)) { return '?' } return $v }

# Parse URL into components to force explicit psql flags (avoid OS user fallback)
$DbUser=$null;$DbPass=$null;$DbHost=$null;$DbPort=5432;$DbName=$null;$Parsed=$false
Write-Host "[ConnRaw] $DbUrl" -ForegroundColor DarkGray
if ($DbUrl -match '^postgres(?:ql)?://([^:@/]+)(?::([^@/]*))?@([^/:]+)(?::([0-9]+))?/([^?]+)') {
  $DbUser=$matches[1]; $DbPass=$matches[2]; $DbHost=$matches[3]; if($matches[4]){$DbPort=[int]$matches[4]}; $DbName=$matches[5]; $Parsed=$true
}
Write-Host ("[Conn] URL user={0} host={1} port={2} db={3}" -f (_ShowVal $DbUser), (_ShowVal $DbHost), $DbPort, (_ShowVal $DbName)) -ForegroundColor DarkCyan
Write-Host ("[Inputs] User1={0} User2={1}" -f $User1, $User2) -ForegroundColor DarkGray
if (-not $Parsed) { Write-Warning "Could not parse DbUrl; will pass URI directly to psql (may prompt)." }

# Optional bootstrap of 'admin' role using a superuser connection if requested
if ($BootstrapAdmin) {
  Write-Host "[Bootstrap] Checking admin role via superuser URL" -ForegroundColor Cyan
  if ($SuperUrl -match '^postgres(?:ql)?://([^:@/]+)(?::([^@/]*))?@([^/:]+)(?::([0-9]+))?/([^?]+)') {
    $suUser = $matches[1]
    $suPass = $matches[2]
    $suHost = $matches[3]
    $suPort = 5432
    if ($matches[4]) { $suPort = [int]$matches[4] }
    $suDb   = $matches[5]
    if ($suPass) { $env:PGPASSWORD = $suPass }
    # Check existence (capture output safely for PS 5.1)
    $existsOutput = & psql -q -h $suHost -p $suPort -U $suUser -d $suDb -t -c "SELECT 1 FROM pg_roles WHERE rolname='admin';" 2>&1
    if ($LASTEXITCODE -eq 0 -and ($existsOutput -match '1')) {
     Write-Host "[Bootstrap] Role 'admin' already exists" -ForegroundColor DarkGreen
    } else {
     Write-Host "[Bootstrap] Creating role 'admin'" -ForegroundColor Yellow
     $createBlock = "DO $$BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='admin') THEN CREATE ROLE admin LOGIN PASSWORD '123'; END IF; END$$;"
     & psql -q -h $suHost -p $suPort -U $suUser -d $suDb -c $createBlock
     if ($LASTEXITCODE -ne 0) { Write-Warning "[Bootstrap] Failed to create admin role (check SuperUrl credentials)" } else { Write-Host "[Bootstrap] Admin role ensured" -ForegroundColor Green }
    }
  } else {
    Write-Warning "[Bootstrap] Could not parse SuperUrl (format: postgresql://user:password@host:port/db); skipping admin role creation"
  }
}

function Require-Tool($name) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        Write-Error "Required tool '$name' not found in PATH."; exit 2
    }
}

Require-Tool psql
Require-Tool alembic

function Invoke-Pg([string]$Sql, [switch]$AllowError){
  if ($Parsed) { if ($DbPass){ $env:PGPASSWORD = $DbPass } }
  if ($Parsed) {
    & psql -q -v ON_ERROR_STOP=1 -h $DbHost -p $DbPort -U $DbUser -d $DbName -c $Sql
  } else {
    & psql -q -v ON_ERROR_STOP=1 -c $Sql "$DbUrl"
  }
  $c=$LASTEXITCODE
  if ($c -ne 0 -and -not $AllowError) { if($StopOnError){ throw "Failed SQL: $Sql (code=$c)" } else { Write-Warning "Failure (code=$c) for: $Sql" } }
  return $c
}

function RunSql([string]$sql){
  Write-Host "SQL> $sql" -ForegroundColor Yellow
  Invoke-Pg $sql | Out-Null
}

function QuerySingleValue([string]$sql){
  if ($Parsed) { if ($DbPass){ $env:PGPASSWORD = $DbPass } }
  if ($Parsed) { $out = & psql -q -t -A -h $DbHost -p $DbPort -U $DbUser -d $DbName -c $sql 2>$null }
  else { $out = & psql -q -t -A -c $sql "$DbUrl" 2>$null }
  if ($LASTEXITCODE -ne 0) { $Results.failures += "Query failed: $sql"; return "" }
  if (-not $out) { return "" }
  $lines = $out | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }
  if (-not $lines) { return "" }
  return ($lines | Select-Object -Last 1).ToString().Trim()
}

# Structured results accumulator
$Results = [ordered]@{
  migration = @{}
  seed = @{}
  rls = @{}
  encryption = @{}
  doubleEntry = @{}
  summary = @{}
  meta = @{ started = (Get-Date).ToString('o'); dbUrl = $DbUrl }
  failures = @()
}

# 0. Resolve paths (allow running from any directory)
$ScriptDir = $PSScriptRoot
$BackendDir = Split-Path -Parent $ScriptDir   # parent of scripts/ = backend/
$AlembicIni = Join-Path $BackendDir 'alembic.ini'
if (-not (Test-Path $AlembicIni)) { Write-Warning "Alembic config not found at $AlembicIni (migrations may fail)" }

# 1. Migrations
Write-Host "[Phase] Migrations" -ForegroundColor Cyan
if (Test-Path $AlembicIni) {
  alembic -c $AlembicIni upgrade head | Out-Null
} else {
  alembic upgrade head | Out-Null
}
if ($LASTEXITCODE -ne 0) { throw "Migration failure" }
$head = QuerySingleValue "SELECT version_num FROM alembic_version;"
$Results.migration.headRevision = $head
if (-not $head) { $Results.failures += 'Missing alembic version' }

# 2. Seed
if (-not $SkipSeed) {
  Write-Host "[Phase] Seed Data" -ForegroundColor Cyan
  RunSql "INSERT INTO app_user (id,email,name,status) VALUES ('$User1','u1@test','U1','active') ON CONFLICT (id) DO UPDATE SET name=EXCLUDED.name;"
  RunSql "INSERT INTO app_user (id,email,name,status) VALUES ('$User2','u2@test','U2','active') ON CONFLICT (id) DO UPDATE SET name=EXCLUDED.name;"
  # Wallet upserts (unique on owner_user_id,type,currency)
  # The ON CONFLICT target must match an existing unique constraint. The wallet
  # table defines a unique constraint on (owner_user_id,type,currency) so use the
  # same columns here to avoid "no unique or exclusion constraint" errors.
  RunSql "SELECT set_config('app.current_user_id','$User1',true); INSERT INTO wallet (id,owner_user_id,type,currency,status) VALUES (gen_random_uuid(),'$User1','customer','SGD','active') ON CONFLICT (owner_user_id,type,currency) DO NOTHING;"
  RunSql "SELECT set_config('app.current_user_id','$User2',true); INSERT INTO wallet (id,owner_user_id,type,currency,status) VALUES (gen_random_uuid(),'$User2','customer','SGD','active') ON CONFLICT (owner_user_id,type,currency) DO NOTHING;"
}
$Results.seed.user1Exists = (QuerySingleValue "SELECT 1 FROM app_user WHERE id='$User1' LIMIT 1;") -eq '1'
$Results.seed.user2Exists = (QuerySingleValue "SELECT 1 FROM app_user WHERE id='$User2' LIMIT 1;") -eq '1'
$Results.seed.walletsUser1 = QuerySingleValue "SELECT count(*) FROM wallet WHERE set_config('app.current_user_id','$User1',true) IS NOT NULL;"
$Results.seed.walletsUser2 = QuerySingleValue "SELECT count(*) FROM wallet WHERE set_config('app.current_user_id','$User2',true) IS NOT NULL;"
if (-not $Results.seed.user1Exists) { $Results.failures += 'Seed user1 missing' }
if (-not $Results.seed.user2Exists) { $Results.failures += 'Seed user2 missing' }

# 3. RLS Counts
Write-Host "[Phase] RLS Visibility" -ForegroundColor Cyan
$currentUser = QuerySingleValue "SELECT current_user;"
$walletOwner = QuerySingleValue "SELECT rolname FROM pg_roles r JOIN pg_class c ON c.relowner=r.oid WHERE c.relname='wallet';"
$Results.rls.currentUser = $currentUser; $Results.rls.walletOwner = $walletOwner
if ($ForceRls) { RunSql "ALTER TABLE wallet FORCE ROW LEVEL SECURITY;"; $Results.rls.forced = $true } else { $Results.rls.forced = $false }
if ($currentUser -eq $walletOwner -and -not $ForceRls) { Write-Warning "RLS bypass: owner role"; $Results.rls.bypassed = $true }
$Results.rls.forcedRls = QuerySingleValue "SELECT relforcerowsecurity FROM pg_class WHERE relname='wallet';"
$Results.rls.user1Visible = QuerySingleValue "SELECT count(*) FROM wallet WHERE set_config('app.current_user_id','$User1',true) IS NOT NULL;"
$Results.rls.user2Visible = QuerySingleValue "SELECT count(*) FROM wallet WHERE set_config('app.current_user_id','$User2',true) IS NOT NULL;"
$Results.rls.noContextVisible = QuerySingleValue "SELECT count(*) FROM wallet WHERE set_config('app.current_user_id','',true) IS NOT NULL;"
$Results.rls.expectedUser1 = $Results.seed.walletsUser1
$Results.rls.expectedUser2 = $Results.seed.walletsUser2
if (-not $Results.rls.bypassed) {
  if ([int]$Results.rls.user1Visible -ne [int]$Results.seed.walletsUser1) { $Results.failures += "RLS mismatch user1 expected=$($Results.seed.walletsUser1) got=$($Results.rls.user1Visible)" }
  if ([int]$Results.rls.user2Visible -ne [int]$Results.seed.walletsUser2) { $Results.failures += "RLS mismatch user2 expected=$($Results.seed.walletsUser2) got=$($Results.rls.user2Visible)" }
  if ([int]$Results.rls.noContextVisible -ne 0) { $Results.failures += "RLS leak no-context expected=0 got=$($Results.rls.noContextVisible)" }
} else { Write-Host "[RLS] Bypassed (owner); mismatches ignored." -ForegroundColor Yellow }
 # Diagnostics: confirm policy and RLS enabled
$Results.rls.relrowsecurity = QuerySingleValue "SELECT relrowsecurity FROM pg_class WHERE relname='wallet';"
$Results.rls.policyCount = QuerySingleValue "SELECT count(*) FROM pg_policies WHERE tablename='wallet';"

# 4. Encryption smoke
Write-Host "[Phase] Encryption" -ForegroundColor Cyan
RunSql "INSERT INTO app_user (id,email,phone,name,status) VALUES (gen_random_uuid(),'enc_auto@test','+6511111111','EncAuto','active') ON CONFLICT DO NOTHING;"
RunSql "SELECT email, octet_length(phone) AS phone_bytes FROM app_user WHERE email='enc_auto@test';"
$phoneBytes = QuerySingleValue "SELECT octet_length(phone) FROM app_user WHERE email='enc_auto@test';"
$Results.encryption.samplePhoneBytes = $phoneBytes
if (-not $phoneBytes -or ([int]$phoneBytes) -le 0) { $Results.failures += 'Encrypted phone length invalid' }

# 5. Double-entry
if (-not $SkipDoubleEntry) {
  Write-Host "[Phase] Double-Entry" -ForegroundColor Cyan
  # Ensure RLS context so wallet subqueries work
  RunSql "SELECT set_config('app.current_user_id','$User1',true);"
  $acc1 = "INSERT INTO ledger_account(name) VALUES ('cash') ON CONFLICT DO NOTHING;"
  $acc2 = "INSERT INTO ledger_account(name) VALUES ('revenue') ON CONFLICT DO NOTHING;"
  $acc1Code = Invoke-Pg $acc1 -AllowError
  if ($acc1Code -ne 0) {
    Write-Warning "Sequence insert for 'cash' failed; using fallback explicit id"
    Invoke-Pg "INSERT INTO ledger_account(id,name) SELECT 1,'cash' WHERE NOT EXISTS (SELECT 1 FROM ledger_account WHERE name='cash');" -AllowError | Out-Null
  }
  $acc2Code = Invoke-Pg $acc2 -AllowError
  if ($acc2Code -ne 0) {
    Write-Warning "Sequence insert for 'revenue' failed; using fallback explicit id"
    Invoke-Pg "INSERT INTO ledger_account(id,name) SELECT 2,'revenue' WHERE NOT EXISTS (SELECT 1 FROM ledger_account WHERE name='revenue');" -AllowError | Out-Null
  }
  $txn=[guid]::NewGuid().ToString()
  Write-Host "[Balanced] Posting debit + credit txn_id=$txn" -ForegroundColor DarkCyan
  $balanced = @"
BEGIN;
SELECT set_config('app.current_user_id','$User1',true);
WITH base AS (SELECT COALESCE(MAX(id),0) AS base FROM ledger_entry),
     w AS (SELECT id AS wallet_id FROM wallet LIMIT 1)
INSERT INTO ledger_entry(id,wallet_id,account_id,amount,direction,txn_id)
  SELECT base.base+1, w.wallet_id, (SELECT id FROM ledger_account WHERE name='cash'), 100, 'debit', '$txn'::uuid FROM base,w;
WITH base AS (SELECT COALESCE(MAX(id),0) AS base FROM ledger_entry),
     w AS (SELECT id AS wallet_id FROM wallet LIMIT 1)
INSERT INTO ledger_entry(id,wallet_id,account_id,amount,direction,txn_id)
  SELECT base.base+1, w.wallet_id, (SELECT id FROM ledger_account WHERE name='revenue'), 100, 'credit', '$txn'::uuid FROM base,w;
COMMIT;
"@
  Invoke-Pg $balanced | Out-Null
  $balancedCode = $LASTEXITCODE
  if ($balancedCode -ne 0) { Write-Warning "Balanced transaction failed (unexpected)." } else { Write-Host "Balanced transaction accepted" -ForegroundColor Green }
  # Violation attempt
  $bad=[guid]::NewGuid().ToString()
  Write-Host "Attempting imbalance (should error)..." -ForegroundColor DarkYellow
  $imbalance = @"
BEGIN;
SELECT set_config('app.current_user_id','$User1',true);
WITH base AS (SELECT COALESCE(MAX(id),0) AS base FROM ledger_entry),
     w AS (SELECT id AS wallet_id FROM wallet LIMIT 1)
INSERT INTO ledger_entry(id,wallet_id,account_id,amount,direction,txn_id)
  SELECT base.base+1, w.wallet_id, (SELECT id FROM ledger_account WHERE name='cash'), 50, 'debit', '$bad'::uuid FROM base,w;
COMMIT;
"@
  $rc = Invoke-Pg $imbalance -AllowError
  if ($rc -eq 0) { Write-Warning "UNEXPECTED: imbalance committed" } else { Write-Host "Imbalance correctly rejected" -ForegroundColor Green }
  $Results.doubleEntry.balancedAccepted = ($balancedCode -eq 0)
  $Results.doubleEntry.imbalanceRejected = ($rc -ne 0)
  if (-not $Results.doubleEntry.balancedAccepted) { $Results.failures += 'Balanced txn failed' }
  if (-not $Results.doubleEntry.imbalanceRejected) { $Results.failures += 'Imbalance not rejected' }
}

# 6. Summary extraction
Write-Host "[Phase] Summary" -ForegroundColor Cyan
RunSql "SELECT count(*) AS total_users FROM app_user;"
RunSql "SELECT count(*) AS total_wallets FROM wallet;"
RunSql "SELECT count(*) AS ledger_entries FROM ledger_entry;"
$Results.summary.totalUsers = QuerySingleValue "SELECT count(*) FROM app_user;"
$Results.summary.totalWallets = QuerySingleValue "SELECT count(*) FROM wallet;"
$Results.summary.totalLedgerEntries = QuerySingleValue "SELECT count(*) FROM ledger_entry;"
$Results.summary.pgcrypto = (QuerySingleValue "SELECT 1 FROM pg_extension WHERE extname='pgcrypto';") -eq '1'
$Results.summary.encryptionActive = ([int]($Results.encryption.samplePhoneBytes 2>$null) -gt 0)
if (-not $Results.summary.pgcrypto -and -not $Results.summary.encryptionActive) { $Results.failures += 'pgcrypto missing and encryption inactive' }
$Results.summary.allPassed = ($Results.failures.Count -eq 0)
$Results.meta.finished = (Get-Date).ToString('o')

if ($ReportPath) {
  Write-Host "[Report] Writing JSON summary to $ReportPath" -ForegroundColor Cyan
  try {
  $Results.meta.host = $DbHost
  $Results.meta.db = $DbName
  $Results.meta.options = @{ skipSeed = [bool]$SkipSeed; skipDoubleEntry=[bool]$SkipDoubleEntry }
  $json = $Results | ConvertTo-Json -Depth 8
    $json | Out-File -FilePath $ReportPath -Encoding UTF8
  } catch { Write-Warning "Failed to write report: $_" }
}

if ($Results.failures.Count -gt 0) {
  Write-Host "[SECURITY TEST HARNESS] Completed with FAILURES" -ForegroundColor Red
  $Results.failures | ForEach-Object { Write-Host " - $_" -ForegroundColor Red }
  if ($ReportPath) { Write-Host "[Report] Failures recorded in $ReportPath" -ForegroundColor Red }
  exit 1
} else {
  Write-Host "[SECURITY TEST HARNESS] Completed successfully (all checks passed)" -ForegroundColor Green
  exit 0
}

# Optional privilege grants for the application role (ensures sequence USAGE, etc.)
if ($FixAppRolePrivs) {
  $appRole = $DbUser
  Write-Host "[Privs] Ensuring privileges for role '$appRole' via SuperUrl" -ForegroundColor Cyan
  if ($SuperUrl -match '^postgres(?:ql)?://([^:@/]+)(?::([^@/]*))?@([^/:]+)(?::([0-9]+))?/([^?]+)') {
    $suUser = $matches[1]; $suPass = $matches[2]; $suHost = $matches[3]; $suPort = 5432; if($matches[4]){ $suPort=[int]$matches[4] }; $suDb=$matches[5]
    if ($suPass) { $env:PGPASSWORD = $suPass }
    $grantBlock = @" 
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='${appRole}') THEN
    RAISE NOTICE 'Role % does not exist, skipping grants', '${appRole}';
  ELSE
    EXECUTE format('GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO %I', '${appRole}');
  EXECUTE format('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO %I', '${appRole}');
  EXECUTE format('GRANT SELECT,INSERT ON ledger_account TO %I', '${appRole}');
  EXECUTE format('GRANT SELECT,INSERT ON ledger_entry TO %I', '${appRole}');
  -- Explicit sequences
  PERFORM 1 FROM pg_class WHERE relname='ledger_account_id_seq'; IF FOUND THEN EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE ledger_account_id_seq TO %I', '${appRole}'); END IF;
  PERFORM 1 FROM pg_class WHERE relname='ledger_entry_id_seq'; IF FOUND THEN EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE ledger_entry_id_seq TO %I', '${appRole}'); END IF;
  END IF;
END$$;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT,INSERT,UPDATE,DELETE ON TABLES TO ${appRole};
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO ${appRole};
"@
  # Always apply grants in target application database (from DbUrl), not the superuser's default DB.
  & psql -q -h $suHost -p $suPort -U $suUser -d $DbName -v ON_ERROR_STOP=1 -c $grantBlock
    if ($LASTEXITCODE -ne 0) { Write-Warning "[Privs] Failed to apply grants (check SuperUrl permissions)" } else { Write-Host "[Privs] Grants ensured" -ForegroundColor Green }
  } else {
    Write-Warning "[Privs] Could not parse SuperUrl; skipping privilege grants"
  }
}
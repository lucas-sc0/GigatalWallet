param(
	[string]$DbUrl,
	[string]$User1,
	[string]$User2,
	[switch]$SkipDoubleEntry,
	[switch]$SkipSeed,
	[switch]$StopOnError,
	[switch]$BootstrapAdmin,
	[string]$SuperUrl,
	[string]$ReportPath,
	[switch]$ForceRls,
	[switch]$FixAppRolePrivs,
	[Parameter(ValueFromRemainingArguments=$true)][string[]]$Rest
)

$target = Join-Path -Path $PSScriptRoot -ChildPath 'backend\scripts\run_security_tests.ps1'
if (-not (Test-Path $target)) { Write-Error "Underlying script not found: $target"; exit 2 }

$forward = @{}
if ($PSBoundParameters.ContainsKey('DbUrl')) { $forward['DbUrl'] = $DbUrl }
if ($PSBoundParameters.ContainsKey('User1')) { $forward['User1'] = $User1 }
if ($PSBoundParameters.ContainsKey('User2')) { $forward['User2'] = $User2 }
if ($PSBoundParameters.ContainsKey('SkipDoubleEntry')) { $forward['SkipDoubleEntry'] = $true }
if ($PSBoundParameters.ContainsKey('SkipSeed')) { $forward['SkipSeed'] = $true }
if ($PSBoundParameters.ContainsKey('StopOnError')) { $forward['StopOnError'] = $true }
if ($PSBoundParameters.ContainsKey('BootstrapAdmin')) { $forward['BootstrapAdmin'] = $true }
if ($PSBoundParameters.ContainsKey('SuperUrl')) { $forward['SuperUrl'] = $SuperUrl }
if ($PSBoundParameters.ContainsKey('ReportPath')) { $forward['ReportPath'] = $ReportPath }
if ($PSBoundParameters.ContainsKey('ForceRls')) { $forward['ForceRls'] = $true }
if ($PSBoundParameters.ContainsKey('FixAppRolePrivs')) { $forward['FixAppRolePrivs'] = $true }

Write-Host "[Wrapper] Delegating to $target with params: $($forward.Keys -join ', ')" -ForegroundColor Cyan

& $target @forward @Rest
exit $LASTEXITCODE

import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react'
import { useAuth } from '../../services/AuthProvider'
import { useApi, AdminTopUpResponse } from '../../services/api'

type WalletRow = {
  user_id: string
  email: string | null
  user_created_at: string
  wallet_id: string | null
  wallet_type: string
  currency: string
  balance_cents: number | null
  sensitive_redacted?: boolean
}

type AdminDash = {
  total_customers: number
  total_merchants: number
  total_admins: number
  total_external_auditors?: number
  wallets: WalletRow[]
  topup_limits?: {
    max_amount_cents: number
    wallet_daily_limit: number
    admin_daily_limit: number
  }
}

type WalletOption = {
  id: string
  label: string
  currency: string
  owner: string
}

type TopUpSuccessState = {
  payload: AdminTopUpResponse
  currency: string
  walletLabel: string
}

function formatCents(cents: number, currency: string) {
  try {
    return (cents / 100).toLocaleString(undefined, { style: 'currency', currency })
  } catch {
    return `${currency} ${(cents / 100).toFixed(2)}`
  }
}

function formatCurrencyString(value: string, currency: string) {
  const num = Number(value)
  if (!Number.isFinite(num)) return `${value} ${currency}`
  try {
    return num.toLocaleString(undefined, { style: 'currency', currency })
  } catch {
    return `${currency} ${num.toFixed(2)}`
  }
}

function SensitiveBlur({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center gap-1">
      <span
        className="inline-block px-2 py-0.5 rounded bg-gray-200 text-gray-600 select-none"
        style={{ filter: 'blur(5px)' }}
        aria-hidden="true"
        title="Hidden for this role"
      >
        {label}
      </span>
      <span className="sr-only">Hidden for this role</span>
    </span>
  )
}

export default function Admin() {
  const { token, hasRole } = useAuth()
  const api = useApi()

  const [data, setData] = useState<AdminDash | null>(null)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const [selectedWalletId, setSelectedWalletId] = useState<string>('')
  const [amount, setAmount] = useState<string>('')
  const [reason, setReason] = useState<string>('')
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [formSuccess, setFormSuccess] = useState<TopUpSuccessState | null>(null)

  const canTopUp = hasRole('admin')

  const loadDashboard = useCallback(async () => {
    if (!token) return
    setLoading(true)
    setErr(null)
    try {
      const res = await api.adminDashboard()
      setData(res)
    } catch (e: any) {
      setErr(e?.message || 'Failed to load admin overview')
    } finally {
      setLoading(false)
    }
  }, [api, token])

  useEffect(() => {
    loadDashboard()
  }, [loadDashboard])

  const walletOptions = useMemo(() => {
    if (!data?.wallets?.length) return []
    const seen = new Map<string, WalletOption>()
    for (const w of data.wallets) {
      if (!w.wallet_id) continue
      if (seen.has(w.wallet_id)) continue
      const owner = w.email || w.user_id
      const label = `${w.currency.toUpperCase()} - ${owner} - ${w.wallet_id.slice(0, 6)}...`
      seen.set(w.wallet_id, {
        id: w.wallet_id,
        label,
        currency: w.currency.toUpperCase(),
        owner,
      })
    }
    return Array.from(seen.values()).sort((a, b) => a.owner.localeCompare(b.owner))
  }, [data?.wallets])

  const selectedWalletMeta = useMemo(
    () => walletOptions.find(opt => opt.id === selectedWalletId) || null,
    [walletOptions, selectedWalletId]
  )

  const limits = data?.topup_limits
  const maxAmountDisplay =
    limits && selectedWalletMeta
      ? formatCents(limits.max_amount_cents, selectedWalletMeta.currency)
      : limits
        ? (limits.max_amount_cents / 100).toLocaleString()
        : null

  const handleSubmit = async (evt: FormEvent) => {
    evt.preventDefault()
    if (!canTopUp) return

    setFormError(null)
    setFormSuccess(null)

    if (!selectedWalletMeta) {
      setFormError('Please choose a wallet to top up.')
      return
    }

    const trimmedAmount = amount.trim()
    if (!trimmedAmount) {
      setFormError('Amount is required.')
      return
    }

    if (!/^\d+(\.\d{1,2})?$/.test(trimmedAmount)) {
      setFormError('Amount must be a positive number with up to two decimal places.')
      return
    }

    setSubmitting(true)
    try {
      const payload = await api.adminTopUp({
        wallet_id: selectedWalletMeta.id,
        currency: selectedWalletMeta.currency,
        amount: trimmedAmount,
        reason: reason.trim() ? reason.trim() : undefined,
      })

      setFormSuccess({
        payload,
        currency: selectedWalletMeta.currency,
        walletLabel: selectedWalletMeta.label,
      })
      setAmount('')
      setReason('')
      await loadDashboard()
    } catch (e: any) {
      setFormError(e?.message || 'Top-up failed')
    } finally {
      setSubmitting(false)
    }
  }

  if (err) return <div className="text-red-700 bg-red-50 rounded p-3">{err}</div>
  if (!data || (loading && !formSuccess)) return <div>Loading...</div>

  const redactionActive = data.wallets.some(w => w.sensitive_redacted)

  return (
    <div className="space-y-6">
      {canTopUp && (
        <div className="bg-white rounded-2xl shadow p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">Wallet Top-up</h2>
            {limits && (
              <div className="text-xs text-gray-600 flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-3">
                <span>Max per top-up: {maxAmountDisplay ?? 'n/a'}</span>
                <span>Wallet limit: {limits.wallet_daily_limit > 0 ? `${limits.wallet_daily_limit} / 24h` : 'Unlimited'}</span>
                <span>Admin limit: {limits.admin_daily_limit > 0 ? `${limits.admin_daily_limit} / 24h` : 'Unlimited'}</span>
              </div>
            )}
          </div>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="wallet-select">Wallet</label>
              <select
                id="wallet-select"
                value={selectedWalletId}
                onChange={evt => setSelectedWalletId(evt.target.value)}
                className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring focus:ring-indigo-200"
              >
                <option value="">Select wallet...</option>
                {walletOptions.map(opt => (
                  <option key={opt.id} value={opt.id}>{opt.label}</option>
                ))}
              </select>
              {!walletOptions.length && (
                <p className="mt-1 text-xs text-gray-500">No wallet data available. Try refreshing the dashboard.</p>
              )}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-[1fr_auto] gap-3 items-end">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="topup-amount">Amount</label>
                <input
                  id="topup-amount"
                  type="text"
                  inputMode="decimal"
                  value={amount}
                  onChange={evt => setAmount(evt.target.value)}
                  placeholder="e.g. 100.00"
                  className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring focus:ring-indigo-200"
                />
              </div>
              <div className="text-sm text-gray-600 sm:text-right">
                <div className="font-medium text-gray-700">Currency</div>
                <div>{selectedWalletMeta?.currency ?? '--'}</div>
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="topup-reason">Reason (optional)</label>
              <textarea
                id="topup-reason"
                value={reason}
                onChange={evt => setReason(evt.target.value)}
                rows={3}
                maxLength={280}
                className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring focus:ring-indigo-200 resize-y"
                placeholder="Add an audit note for this top-up (max 280 characters)"
              />
            </div>
            {formError && <div className="text-sm text-red-600">{formError}</div>}
            {formSuccess && (
              <div className="text-sm text-green-600 bg-green-50 border border-green-200 rounded-lg px-3 py-2">
                Top-up successful for {formSuccess.walletLabel}. Transaction {formSuccess.payload.tx_id.slice(0, 8)}... credited {formatCurrencyString(formSuccess.payload.amount, formSuccess.currency)}.
                New balance: {formatCurrencyString(formSuccess.payload.new_balance, formSuccess.currency)}.
                Wallet quota remaining today: {formSuccess.payload.wallet_remaining}. Admin quota remaining: {formSuccess.payload.admin_remaining}.
              </div>
            )}
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={submitting || !selectedWalletMeta}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-500 disabled:opacity-60 disabled:cursor-not-allowed"
              >
                {submitting ? 'Processing...' : 'Submit Top-up'}
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl shadow p-4">
          <div className="text-sm text-gray-500">Total Customers</div>
          <div className="text-2xl font-semibold">{data.total_customers}</div>
        </div>
        <div className="bg-white rounded-2xl shadow p-4">
          <div className="text-sm text-gray-500">Total Merchants</div>
          <div className="text-2xl font-semibold">{data.total_merchants}</div>
        </div>
        <div className="bg-white rounded-2xl shadow p-4">
          <div className="text-sm text-gray-500">Total Admins</div>
          <div className="text-2xl font-semibold">{data.total_admins}</div>
        </div>
        {typeof data.total_external_auditors === 'number' && (
          <div className="bg-white rounded-2xl shadow p-4">
            <div className="text-sm text-gray-500">Total External Auditors</div>
            <div className="text-2xl font-semibold">{data.total_external_auditors}</div>
          </div>
        )}
      </div>

      {redactionActive && (
        <div className="bg-amber-50 border border-amber-200 text-amber-800 rounded-2xl px-4 py-3 text-sm">
          Detailed wallet balances remain hidden for administrator accounts. External Auditors may view the unredacted data.
        </div>
      )}

      <div className="bg-white rounded-2xl shadow p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
          <h2 className="text-lg font-semibold">Accounts Overview</h2>
          <div className="flex items-center gap-2 text-sm text-gray-500">
            <span>{data.wallets.length} wallets</span>
            {redactionActive && (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-amber-100 text-amber-700 text-xs font-medium">
                Sensitive data hidden
              </span>
            )}
          </div>
        </div>
        <div className="overflow-auto">
          <table className="min-w-full text-sm">
            <thead className="text-left text-gray-600">
              <tr>
                <th className="py-2 pr-4">User</th>
                <th className="py-2 pr-4">Created</th>
                <th className="py-2 pr-4">Wallet</th>
                <th className="py-2 pr-4">Type</th>
                <th className="py-2 pr-4">Balance</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {data.wallets.map(w => {
                const redacted = Boolean(w.sensitive_redacted)
                return (
                  <tr key={`${w.wallet_id ?? w.user_id}-${w.currency}`}>
                    <td className="py-2 pr-4">
                      {redacted ? (
                        <>
                          <div className="font-medium truncate"><SensitiveBlur label="User" /></div>
                          <div className="text-gray-500 truncate"><SensitiveBlur label="ID" /></div>
                        </>
                      ) : (
                        <>
                          <div className="font-medium truncate">{w.email || w.user_id}</div>
                          <div className="text-gray-500 truncate">{w.user_id}</div>
                        </>
                      )}
                    </td>
                    <td className="py-2 pr-4">{new Date(w.user_created_at).toLocaleString()}</td>
                    <td className="py-2 pr-4 truncate max-w-[12rem]">
                      {redacted ? (
                        <SensitiveBlur label="Wallet ID" />
                      ) : (
                        w.wallet_id ?? 'N/A'
                      )}
                    </td>
                    <td className="py-2 pr-4 capitalize">{w.wallet_type}</td>
                    <td className="py-2 pr-4">
                      {redacted || w.balance_cents == null
                        ? <SensitiveBlur label="Balance" />
                        : formatCents(w.balance_cents, w.currency)}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

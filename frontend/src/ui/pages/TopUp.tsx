import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react'
import { useApi, TopUpResponse, TopUpLimits } from '../../services/api'

type WalletSummary = {
  id: string
  label: string
  currency: string
  type: string
}

type SuccessState = {
  payload: TopUpResponse
  wallet: WalletSummary
}

function formatCurrency(value: string, currency: string) {
  const num = Number(value)
  if (!Number.isFinite(num)) return `${value} ${currency}`
  try {
    return num.toLocaleString(undefined, { style: 'currency', currency })
  } catch {
    return `${currency} ${num.toFixed(2)}`
  }
}

export default function TopUp() {
  const api = useApi()

  const [wallets, setWallets] = useState<WalletSummary[]>([])
  const [limits, setLimits] = useState<TopUpLimits | null>(null)
  const [loading, setLoading] = useState(true)
  const [err, setErr] = useState<string | null>(null)

  const [selectedWalletId, setSelectedWalletId] = useState('')
  const [amount, setAmount] = useState('')
  const [reason, setReason] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [success, setSuccess] = useState<SuccessState | null>(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    setErr(null)
    try {
      const [walletData, limitData] = await Promise.all([
        api.myWallets(),
        api.topUpLimits(),
      ])

      const mapped: WalletSummary[] = (walletData || []).map((w: any) => ({
        id: w.id,
        label: `${(w.currency || '').toUpperCase()} - ${w.type || 'wallet'} - ${String(w.id || '').slice(0, 6)}...`,
        currency: String(w.currency || 'SGD').toUpperCase(),
        type: w.type || 'wallet',
      }))

      mapped.sort((a, b) => a.currency.localeCompare(b.currency) || a.type.localeCompare(b.type))

      setWallets(mapped)
      setLimits(limitData as TopUpLimits)
      if (mapped.length && !selectedWalletId) {
        setSelectedWalletId(mapped[0].id)
      }
    } catch (e: any) {
      setErr(e?.message || 'Failed to load wallets')
    } finally {
      setLoading(false)
    }
  }, [api, selectedWalletId])

  useEffect(() => {
    loadData()
  }, [loadData])

  const selectedWallet = useMemo(
    () => wallets.find(w => w.id === selectedWalletId) || null,
    [wallets, selectedWalletId],
  )

  const maxAmountDisplay = useMemo(() => {
    if (!limits) return null
    if (!selectedWallet) {
      const amount = limits.max_amount_cents / 100
      return amount.toLocaleString()
    }
    return formatCurrency(String(limits.max_amount_cents / 100), selectedWallet.currency)
  }, [limits, selectedWallet])

  const handleSubmit = async (evt: FormEvent) => {
    evt.preventDefault()
    setFormError(null)
    setSuccess(null)

    if (!selectedWallet) {
      setFormError('Please select a wallet to top up.')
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
      const payload = await api.topUp({
        wallet_id: selectedWallet.id,
        currency: selectedWallet.currency,
        amount: trimmedAmount,
        reason: reason.trim() ? reason.trim() : undefined,
      })
      setSuccess({ payload, wallet: selectedWallet })
      setAmount('')
      setReason('')
      await loadData()
    } catch (e: any) {
      setFormError(e?.message || 'Top-up failed')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading && !wallets.length) return <div>Loading...</div>
  if (err) return <div className="text-red-700 bg-red-50 rounded p-3">{err}</div>

  if (!wallets.length) {
    return (
      <div className="bg-white rounded-2xl shadow p-6 text-center text-sm text-gray-600">
        No wallets available for top-up. Try refreshing or contact support.
      </div>
    )
  }

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div className="bg-white rounded-2xl shadow p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-lg font-semibold">Top Up Wallet</h1>
          {limits && (
            <div className="text-xs text-gray-600 flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-3">
              <span>Max per top-up: {maxAmountDisplay ?? 'n/a'}</span>
              <span>Wallet limit: {limits.wallet_daily_limit > 0 ? `${limits.wallet_daily_limit} / 24h` : 'Unlimited'}</span>
              <span>Your limit: {limits.user_daily_limit > 0 ? `${limits.user_daily_limit} / 24h` : 'Unlimited'}</span>
            </div>
          )}
        </div>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="wallet">Wallet</label>
            <select
              id="wallet"
              value={selectedWalletId}
              onChange={evt => setSelectedWalletId(evt.target.value)}
              className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring focus:ring-indigo-200"
            >
              {wallets.map(w => (
                <option key={w.id} value={w.id}>{w.label}</option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-[1fr_auto] gap-3 items-end">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="amount">Amount</label>
              <input
                id="amount"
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
              <div>{selectedWallet?.currency ?? '--'}</div>
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="reason">Reason (optional)</label>
            <textarea
              id="reason"
              value={reason}
              onChange={evt => setReason(evt.target.value)}
              rows={3}
              maxLength={280}
              className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring focus:ring-indigo-200 resize-y"
              placeholder="Add a note for your records (max 280 characters)"
            />
          </div>
          {formError && <div className="text-sm text-red-600">{formError}</div>}
          {success && (
            <div className="text-sm text-green-600 bg-green-50 border border-green-200 rounded-lg px-3 py-2">
              Top-up complete for {success.wallet.label}. Transaction {success.payload.tx_id.slice(0, 8)}... credited {formatCurrency(success.payload.amount, success.wallet.currency)}.
              New balance: {formatCurrency(success.payload.new_balance, success.wallet.currency)}.
              Wallet quota remaining today: {success.payload.wallet_remaining}. Your quota remaining: {success.payload.admin_remaining}.
            </div>
          )}
          <div className="flex justify-end">
            <button
              type="submit"
              disabled={submitting || !selectedWallet}
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-500 disabled:opacity-60 disabled:cursor-not-allowed"
            >
              {submitting ? 'Processing...' : 'Submit Top-up'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

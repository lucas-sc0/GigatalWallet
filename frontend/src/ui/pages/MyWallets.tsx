import { useEffect, useState } from 'react'
import { useApi } from '../../services/api'
import { useAuth } from '../../services/AuthProvider'
import { getWalletBalance } from '../../services/api'

type Wallet = {
  id: string
  owner_user_id: string
  type: string
  currency: string
  status?: string
  created_at?: string
  balance_cents?: number
}

export default function MyWallets() {
  const api = useApi()
  const { token } = useAuth()
  const [me, setMe] = useState<any>(null)
  const [wallets, setWallets] = useState<Wallet[]>([])
  const [txns, setTxns] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const formatCents = (cents: number | undefined, currency: string) => {
    if (typeof cents !== 'number') return '—'
    try {
      return (cents / 100).toLocaleString(undefined, { style: 'currency', currency })
    } catch {
      // Fallback if currency code not recognized on host
      return `${currency} ${(cents / 100).toFixed(2)}`
    }
  }

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        // ensure user + default wallet exists
        try { await api.bootstrap() } catch {}

        const m = await api.me()
        const ws = await api.myWallets()
        const th = await api.myTransactions(50)

        // If backend already returns balance_cents, use it.
        // Otherwise fetch each balance individually.
        const needBalances = ws.filter((w: Wallet) => typeof w.balance_cents !== 'number')
        if (needBalances.length > 0) {
          const balances = await Promise.all(
            needBalances.map(async w => {
              try {
                const b = await getWalletBalance(token!, w.id)
                return { id: w.id, balance_cents: Math.round(Number(b.balance) * 100) }
              } catch {
                return { id: w.id, balance_cents: undefined }
              }
            })
          )
          const withBalances = ws.map((w: Wallet) => {
            const found = balances.find(b => b.id === w.id)
            return found ? { ...w, balance_cents: found.balance_cents } : w
          })
          if (!cancelled) {
            setMe(m)
            setWallets(withBalances)
            setTxns(th)
          }
        } else {
          if (!cancelled) {
            setMe(m)
            setWallets(ws)
            setTxns(th)
          }
        }
      } catch (e: any) {
        if (!cancelled) setError(e.message ?? String(e))
      } finally {
        if (!cancelled) setLoading(false)
      }
    })()
    return () => { cancelled = true }
  }, [])

  if (loading) return <div className="p-4">Loading…</div>
  if (error) return <div className="p-4 text-red-600">{error}</div>

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl shadow p-4">
        <h1 className="text-2xl font-semibold">
          Welcome{me?.given_name || me?.family_name || me?.name || me?.email ? ',' : ''}
          {' '}
          {(
            me?.name ||
            [me?.given_name, me?.family_name].filter(Boolean).join(' ') ||
            me?.preferred_username ||
            me?.email ||
            'Customer'
          )}
        </h1>
      </div>

      <div className="bg-white rounded-2xl shadow p-4">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-lg font-semibold">My Wallets</h2>
          <span className="text-sm text-gray-500">{wallets.length} wallet(s)</span>
        </div>

        <ul className="divide-y">
          {wallets.map(w => (
            <li key={w.id} className="py-3 flex items-center justify-between">
              <div className="min-w-0">
                <div className="font-medium truncate">
                  {w.type.toUpperCase()} • {w.currency}
                </div>
                <div className="text-sm text-gray-500 truncate">{w.id}</div>
              </div>
              <div className="flex items-center gap-3">
                <span className="inline-flex items-center rounded-full bg-gray-100 px-3 py-1 text-sm">
                  {formatCents(w.balance_cents, w.currency)}
                </span>
                <span className="text-sm text-gray-600">{w.status ?? 'active'}</span>
              </div>
            </li>
          ))}
          {wallets.length === 0 && (
            <li className="py-6 text-gray-500">No wallets yet.</li>
          )}
        </ul>
      </div>

      <div className="bg-white rounded-2xl shadow p-4">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-lg font-semibold">Transaction History</h2>
          <span className="text-sm text-gray-500">{txns.length}</span>
        </div>

        {txns.length === 0 ? (
          <div className="py-6 text-gray-500">No transaction history. Make a transfer today!</div>
        ) : (
          <ul className="divide-y">
            {txns.map((t) => {
              const amt = formatCents(t.amount_cents, t.currency)
              const fromName = t.src_name || t.src_email || (t.src_wallet_id ? String(t.src_wallet_id) : '—')
              const toName = t.dst_name || t.dst_email || (t.dst_wallet_id ? String(t.dst_wallet_id) : '—')
              return (
                <li key={t.id} className="py-3">
                  <div className="flex items-center justify-between">
                    <div className="min-w-0">
                      <div className="font-medium truncate">{fromName} → {toName}</div>
                      <div className="text-sm text-gray-500 truncate">
                        {(t.src_wallet_label || (t.src_wallet_id ? String(t.src_wallet_id) : 'Initial top-up'))} → {(t.dst_wallet_label || t.dst_wallet_id || '—')} • {new Date(t.created_at).toLocaleString()}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="font-medium">{amt}</div>
                      <div className="text-xs text-gray-500 uppercase tracking-wide">{t.currency}</div>
                    </div>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </div>
  )
}

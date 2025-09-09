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
          }
        } else {
          if (!cancelled) {
            setMe(m)
            setWallets(ws)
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
        <h2 className="text-lg font-semibold mb-2">Signed in</h2>
        <pre className="text-sm bg-gray-50 p-3 rounded-lg overflow-auto">
          {JSON.stringify(me, null, 2)}
        </pre>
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
    </div>
  )
}

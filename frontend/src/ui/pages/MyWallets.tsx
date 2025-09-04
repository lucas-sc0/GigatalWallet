import { useEffect, useState } from 'react'
import { useApi } from '../../services/api'
type Wallet = { id: string; owner_user_id: string; type: string; currency: string; status?: string; created_at?: string }

export default function MyWallets() {
  const api = useApi()
  const [me, setMe] = useState<any>(null)
  const [wallets, setWallets] = useState<Wallet[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    (async () => {
      try { await api.bootstrap() } catch {}
      try { const m = await api.me(); const w = await api.myWallets(); setMe(m); setWallets(w) }
      catch (e: any) { setError(e.message) }
      finally { setLoading(false) }
    })()
  }, [])

  if (loading) return <div className="p-4">Loading…</div>
  if (error) return <div className="p-4 text-red-600">{error}</div>

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl shadow p-4">
        <h2 className="text-lg font-semibold mb-2">Signed in</h2>
        <pre className="text-sm bg-gray-50 p-3 rounded-lg overflow-auto">{JSON.stringify(me, null, 2)}</pre>
      </div>
      <div className="bg-white rounded-2xl shadow p-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">My Wallets</h2>
          <span className="text-sm text-gray-500">{wallets.length} wallet(s)</span>
        </div>
        <ul className="divide-y">
          {wallets.map(w => (
            <li key={w.id} className="py-3 flex items-center justify-between">
              <div>
                <div className="font-medium">{w.type.toUpperCase()} • {w.currency}</div>
                <div className="text-sm text-gray-500">{w.id}</div>
              </div>
              <div className="text-sm">{w.status ?? 'active'}</div>
            </li>
          ))}
          {wallets.length === 0 && <li className="py-6 text-gray-500">No wallets yet.</li>}
        </ul>
      </div>
    </div>
  )
}

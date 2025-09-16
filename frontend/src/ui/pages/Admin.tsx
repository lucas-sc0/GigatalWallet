import { useEffect, useState } from 'react'
import { useAuth } from '../../services/AuthProvider'
import { APP_CFG } from '../../lib/config'

type WalletRow = {
  user_id: string
  email: string
  user_created_at: string
  wallet_id: string
  wallet_type: string
  currency: string
  balance_cents: number
}

type AdminDash = {
  total_customers: number
  total_merchants: number
  total_admins: number
  wallets: WalletRow[]
}

function formatCents(cents: number, currency: string) {
  try { return (cents / 100).toLocaleString(undefined, { style: 'currency', currency }) }
  catch { return `${currency} ${(cents/100).toFixed(2)}` }
}

export default function Admin() {
  const { token } = useAuth()
  const [data, setData] = useState<AdminDash | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    if (!token) return
    ;(async () => {
      try {
        const res = await fetch(`${APP_CFG.BACKEND_URL}/admin/dashboard`, {
          headers: { Authorization: `Bearer ${token}` },
          credentials: 'include',
        })
        if (!res.ok) throw new Error(await res.text())
        setData(await res.json())
      } catch (e: any) {
        setErr(e.message || 'Failed to load admin overview')
      }
    })()
  }, [token])

  if (err) return <div className="text-red-700 bg-red-50 rounded p-3">{err}</div>
  if (!data) return <div>Loading…</div>

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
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
      </div>

      <div className="bg-white rounded-2xl shadow p-4">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-lg font-semibold">Accounts Overview</h2>
          <span className="text-sm text-gray-500">{data.wallets.length} wallets</span>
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
              {data.wallets.map(w => (
                <tr key={`${w.wallet_id}`}>
                  <td className="py-2 pr-4">
                    <div className="font-medium truncate">{w.email || w.user_id}</div>
                    <div className="text-gray-500 truncate">{w.user_id}</div>
                  </td>
                  <td className="py-2 pr-4">{new Date(w.user_created_at).toLocaleString()}</td>
                  <td className="py-2 pr-4 truncate max-w-[12rem]">{w.wallet_id}</td>
                  <td className="py-2 pr-4 capitalize">{w.wallet_type}</td>
                  <td className="py-2 pr-4">{formatCents(w.balance_cents, w.currency)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

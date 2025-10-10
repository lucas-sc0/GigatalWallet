import { useEffect, useState } from 'react'
import { useAuth } from '../../services/AuthProvider'
import { APP_CFG } from '../../lib/config'

type CurrencyTotals = Record<string, number>

type CustomerRow = {
  user_id: string
  email?: string
  name?: string
  tx_count: number
  grand_total_cents: number
  currency_totals: CurrencyTotals
  last_tx_at?: string
}

type Dashboard = {
  total_customers: number
  currencies: string[]
  totals_by_currency: CurrencyTotals
  customers: CustomerRow[]
}

function formatCents(cents: number | undefined, currency: string) {
  if (typeof cents !== 'number') return '--'
  try { return (cents / 100).toLocaleString(undefined, { style: 'currency', currency }) }
  catch { return `${currency} ${(cents / 100).toFixed(2)}` }
}

export default function Merchant() {
  const { token } = useAuth()
  const [data, setData] = useState<Dashboard | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    if (!token) return
    ;(async () => {
      try {
        const res = await fetch(`${APP_CFG.BACKEND_URL}/merchant/dashboard`, {
          headers: { Authorization: `Bearer ${token}` },
          credentials: 'include',
        })
        if (!res.ok) throw new Error(await res.text())
        setData(await res.json())
      } catch (e: any) {
        setErr(e.message || 'Failed to load dashboard')
      }
    })()
  }, [token])

  if (err) return <div className="text-red-700 bg-red-50 rounded p-3">{err}</div>
  if (!data) return <div>Loading...</div>

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="bg-white rounded-2xl shadow p-4">
          <div className="text-sm text-gray-500">Total Customers</div>
          <div className="text-2xl font-semibold">{data.total_customers}</div>
        </div>
        <div className="bg-white rounded-2xl shadow p-4">
          <div className="text-sm text-gray-500">Total Incoming</div>
          {data.currencies.length === 0 ? (
            <div className="text-gray-500 mt-2">No incoming payments yet.</div>
          ) : (
            <div className="mt-2 flex flex-wrap gap-2">
              {data.currencies.map(cur => (
                <span
                  key={cur}
                  className="inline-flex items-center rounded-full bg-gray-100 px-3 py-1 text-sm font-medium text-gray-700"
                >
                  {formatCents(data.totals_by_currency[cur], cur)}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="bg-white rounded-2xl shadow p-4">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-lg font-semibold">Customers</h2>
          <span className="text-sm text-gray-500">{data.customers.length}</span>
        </div>
        {data.customers.length === 0 ? (
          <div className="py-6 text-gray-500">No customer transactions yet.</div>
        ) : (
          <div className="overflow-auto">
            <table className="min-w-full text-sm">
              <thead className="text-left text-gray-600">
                <tr>
                  <th className="py-2 pr-4">Customer</th>
                  <th className="py-2 pr-4">Tx Count</th>
                  {data.currencies.map(cur => (
                    <th key={cur} className="py-2 pr-4">{cur} Total</th>
                  ))}
                  <th className="py-2 pr-4">Last Activity</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {data.customers.map(c => (
                  <tr key={c.user_id}>
                    <td className="py-2 pr-4">
                      <div className="font-medium truncate">{c.name || c.email || c.user_id}</div>
                      <div className="text-gray-500 truncate">{c.email || c.user_id}</div>
                    </td>
                    <td className="py-2 pr-4">{c.tx_count}</td>
                    {data.currencies.map(cur => (
                      <td key={cur} className="py-2 pr-4">
                        {formatCents(c.currency_totals?.[cur], cur)}
                      </td>
                    ))}
                    <td className="py-2 pr-4">{c.last_tx_at ? new Date(c.last_tx_at).toLocaleString() : '--'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

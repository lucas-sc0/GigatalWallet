import { useEffect, useState } from 'react'
import { useAuth } from '../../services/AuthProvider'
import { APP_CFG } from '../../lib/config'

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
  total_regulators?: number
  wallets: WalletRow[]
}

function formatCents(cents: number, currency: string) {
  try {
    return (cents / 100).toLocaleString(undefined, { style: 'currency', currency })
  } catch {
    return `${currency} ${(cents / 100).toFixed(2)}`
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
  if (!data) return <div>Loading...</div>

  const redactionActive = data.wallets.some(w => w.sensitive_redacted)

  return (
    <div className="space-y-6">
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
        {typeof data.total_regulators === 'number' && (
          <div className="bg-white rounded-2xl shadow p-4">
            <div className="text-sm text-gray-500">Total Regulators</div>
            <div className="text-2xl font-semibold">{data.total_regulators}</div>
          </div>
        )}
      </div>

      {redactionActive && (
        <div className="bg-amber-50 border border-amber-200 text-amber-800 rounded-2xl px-4 py-3 text-sm">
          Detailed wallet identifiers and balances are hidden for administrator accounts. Regulators may view the unredacted data.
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
                  <tr key={w.wallet_id ?? w.user_id}>
                    <td className="py-2 pr-4">
                      <div className="font-medium truncate">{w.email || w.user_id}</div>
                      <div className="text-gray-500 truncate">{w.user_id}</div>
                    </td>
                    <td className="py-2 pr-4">{new Date(w.user_created_at).toLocaleString()}</td>
                    <td className="py-2 pr-4 truncate max-w-[12rem]">
                      {redacted ? <SensitiveBlur label="Wallet ID" /> : (w.wallet_id ?? 'N/A')}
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

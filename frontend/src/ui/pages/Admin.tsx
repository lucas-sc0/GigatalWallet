import { useEffect, useState } from 'react'
import { useAuth } from '../../services/AuthProvider'
import { APP_CFG } from '../../lib/config'

export default function Admin() {
  const { token } = useAuth()
  const [msg, setMsg] = useState<string>('Loading…')

  useEffect(() => {
    if (!token) return
    ;(async () => {
      try {
        const res = await fetch(`${APP_CFG.BACKEND_URL}/admin/ping`, {
          // Use configured backend URL via Vite env/runtime config
          headers: { Authorization: `Bearer ${token}` },
        })
        if (!res.ok) throw new Error(await res.text())
        const j = await res.json()
        setMsg(`Admin OK (sub=${j.sub.slice(0,8)}…)`)
      } catch (e: any) {
        setMsg(e.message || 'Failed to reach admin API')
      }
    })()
  }, [token])

  return (
    <div className="space-y-3">
      <h1 className="text-2xl font-semibold">Admin Dashboard</h1>
      <div className="rounded bg-gray-50 p-3 text-sm">{msg}</div>
      <p className="text-gray-600 text-sm">Role-gated area for admins.</p>
    </div>
  )
}

import { useAuth } from './AuthProvider'
import { APP_CFG } from '../lib/config'

export function useApi() {
  const { token, refreshToken } = useAuth()
  const base = APP_CFG.BACKEND_URL
  async function request(path: string, init?: RequestInit) {
    const t = token || await refreshToken()
    const res = await fetch(`${base}${path}`, {
      ...(init || {}),
      headers: { 'Content-Type': 'application/json', ...(init?.headers || {}), ...(t ? { Authorization: `Bearer ${t}` } : {}) },
      credentials: 'include',
    })
    if (!res.ok) { const text = await res.text(); throw new Error(`${res.status} ${res.statusText}: ${text}`) }
    return res.json()
  }
  return { me: () => request('/me'), myWallets: () => request('/wallets'), bootstrap: () => request('/bootstrap', { method: 'POST' }) }
}

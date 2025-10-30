import { useMemo } from 'react'
import { useAuth } from './AuthProvider.js'
import { APP_CFG } from '../lib/config.js'

export type SecurityModeStatus = {
  enabled: boolean
  updated_at: string
  updated_by?: string | null
}

export type TopUpLimits = {
  max_amount_cents: number
  wallet_daily_limit: number
  user_daily_limit: number
}

export type TopUpPayload = {
  wallet_id: string
  currency: string
  amount: string
  reason?: string | null
}

export type TopUpResponse = {
  tx_id: string
  wallet_id: string
  currency: string
  amount: string
  new_balance: string
  wallet_remaining: number
  admin_remaining: number
}

export type WalletResolveResponse = {
  wallet_id: string
  currency: string
  match_type: 'wallet_id' | 'email' | 'alias'
  owner_email_masked?: string | null
  owner_alias_masked?: string | null
}

export function useApi() {
  const { token, refreshToken } = useAuth()
  const base = APP_CFG.BACKEND_URL

  return useMemo(() => {
    async function readError(res: Response) {
      const ct = res.headers.get('content-type') || ''
      const raw = await res.text()
      if (raw && ct.includes('application/json')) {
        try {
          const parsed = JSON.parse(raw)
          const detail = typeof parsed?.detail === 'string' ? parsed.detail : JSON.stringify(parsed)
          return detail
        } catch {}
      }
      return raw || res.statusText || `HTTP ${res.status}`
    }

    async function request(path: string, init?: RequestInit) {
      const t = token || await refreshToken()
      const res = await fetch(`${base}${path}`, {
        ...(init || {}),
        headers: { 'Content-Type': 'application/json', ...(init?.headers || {}), ...(t ? { Authorization: `Bearer ${t}` } : {}) },
        credentials: 'include',
      })
      if (!res.ok) { const msg = await readError(res); throw new Error(msg) }
      return res.json()
    }

    return {
      me: () => request('/me'),
      myWallets: () => request('/wallets'),
      myTransactions: (limit: number = 50) => request(`/transactions?limit=${limit}`),
      bootstrap: () => request('/bootstrap', { method: 'POST' }),
      securityMode: () => request('/security-mode') as Promise<SecurityModeStatus>,
      setSecurityMode: (enabled: boolean) => request('/security-mode', { method: 'PUT', body: JSON.stringify({ enabled }) }) as Promise<SecurityModeStatus>,
      topUpLimits: () => request('/top-ups/limits') as Promise<TopUpLimits>,
      topUp: (body: TopUpPayload) => request('/top-ups', { method: 'POST', body: JSON.stringify(body) }) as Promise<TopUpResponse>,
      adminDashboard: () => request('/admin/dashboard'),
      adminTopUp: (body: TopUpPayload) => request('/admin/top-ups', { method: 'POST', body: JSON.stringify(body) }) as Promise<TopUpResponse>,
      resolveWallet: (identifier: string, currency: string) =>
        request('/wallets/resolve', { method: 'POST', body: JSON.stringify({ identifier, currency }) }) as Promise<WalletResolveResponse>,
    }
  }, [base, refreshToken, token])
}

export async function getWalletBalance(token: string, walletId: string) {
  const r = await fetch(`${APP_CFG.BACKEND_URL}/wallets/${walletId}/balance`, {
    headers: { Authorization: `Bearer ${token}` },
    credentials: 'include',
  })
  if (!r.ok) throw new Error(await r.text())
  return r.json() as Promise<{ wallet_id: string; currency: string; balance: string }>
}

export async function postSend(
  token: string,
  body: { from_wallet_id: string; to_wallet_id: string; amount: string; currency: string; memo?: string }
) {
  const r = await fetch(`${APP_CFG.BACKEND_URL}/transactions`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    credentials: 'include',
    body: JSON.stringify(body),
  })
  if (!r.ok) {
    const ct = r.headers.get('content-type') || ''
    const raw = await r.text()
    if (raw && ct.includes('application/json')) {
      try {
        const parsed = JSON.parse(raw)
        const msg: string = typeof parsed?.detail === 'string' ? parsed.detail : JSON.stringify(parsed)
        throw new Error(msg)
      } catch (err) {
        if (err instanceof Error) throw err
      }
    }
    throw new Error(raw || r.statusText || `HTTP ${r.status}`)
  }
  return r.json() as Promise<{ tx_id: string; from_wallet_balance: string; to_wallet_balance: string; memo_html?: string | null }>
}

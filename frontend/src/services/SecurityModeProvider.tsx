import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useApi, SecurityModeStatus } from './api.js'
import { useAuth } from './AuthProvider.js'

type SecurityModeContextValue = {
  enabled: boolean
  loading: boolean
  error: string | null
  updatedAt?: string
  updatedBy?: string | null
  canToggle: boolean
  refresh: () => Promise<void>
  setEnabled: (enabled: boolean) => Promise<void>
}

const SecurityModeContext = createContext<SecurityModeContextValue | undefined>(undefined)

type SecurityModeState = {
  enabled: boolean
  loading: boolean
  error: string | null
  updatedAt?: string
  updatedBy?: string | null
}

function toState(res: SecurityModeStatus): SecurityModeState {
  return {
    enabled: res.enabled,
    loading: false,
    error: null,
    updatedAt: res.updated_at,
    updatedBy: res.updated_by ?? null,
  }
}

export const SecurityModeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const api = useApi()
  const { isAuthenticated, initializing, hasRole } = useAuth()
  const [state, setState] = useState<SecurityModeState>({ enabled: true, loading: true, error: null })

  useEffect(() => {
    let cancelled = false
    if (initializing) {
      return () => { cancelled = true }
    }

    if (!isAuthenticated) {
      setState(prev => ({ ...prev, loading: false }))
      return () => { cancelled = true }
    }

    setState(prev => ({ ...prev, loading: true, error: null }))
    ;(async () => {
      try {
        const res = await api.securityMode()
        if (!cancelled) setState(toState(res))
      } catch (err) {
        if (!cancelled) {
          const message = err instanceof Error ? err.message : String(err)
          setState(prev => ({ ...prev, loading: false, error: message }))
        }
      }
    })()

    return () => { cancelled = true }
  }, [api, initializing, isAuthenticated])

  const refresh = useCallback(async () => {
    if (!isAuthenticated) {
      setState(prev => ({ ...prev, loading: false }))
      return
    }
    setState(prev => ({ ...prev, loading: true, error: null }))
    try {
      const res = await api.securityMode()
      setState(toState(res))
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err)
      setState(prev => ({ ...prev, loading: false, error: message }))
      throw err
    }
  }, [api, isAuthenticated])

  const setEnabled = useCallback(async (enabled: boolean) => {
    if (!hasRole('admin')) {
      const message = 'Security mode can only be toggled by administrators'
      setState(prev => ({ ...prev, error: message }))
      throw new Error(message)
    }
    setState(prev => ({ ...prev, loading: true, error: null }))
    try {
      const res = await api.setSecurityMode(enabled)
      setState(toState(res))
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err)
      setState(prev => ({ ...prev, loading: false, error: message }))
      throw err
    }
  }, [api, hasRole])

  const value = useMemo<SecurityModeContextValue>(() => ({
    enabled: state.enabled,
    loading: state.loading,
    error: state.error,
    updatedAt: state.updatedAt,
    updatedBy: state.updatedBy,
    canToggle: hasRole('admin'),
    refresh,
    setEnabled,
  }), [state, hasRole, refresh, setEnabled])

  return (
    <SecurityModeContext.Provider value={value}>
      {children}
    </SecurityModeContext.Provider>
  )
}

export function useSecurityMode() {
  const ctx = useContext(SecurityModeContext)
  if (!ctx) throw new Error('useSecurityMode must be used within SecurityModeProvider')
  return ctx
}

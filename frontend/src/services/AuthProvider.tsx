import React, { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react'
import Keycloak from 'keycloak-js'
import type { KeycloakConfig, KeycloakInitOptions } from 'keycloak-js'
import { getAppConfig } from '../lib/config.js'
type KeycloakClient = InstanceType<typeof Keycloak>

type AuthContextValue = {
  keycloak: KeycloakClient | null
  isAuthenticated: boolean
  initializing: boolean
  token: string | null
  roles: string[]
  login: () => void
  logout: () => void
  refreshToken: () => Promise<string | null>
  hasRole: (role: string) => boolean
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

function cleanupOAuthParams() {
  const url = new URL(window.location.href)
  if (
    url.searchParams.has('code') ||
    url.searchParams.has('state') ||
    url.searchParams.has('session_state') ||
    url.hash.includes('state=')
  ) {
    url.search = ''
    url.hash = ''
    window.history.replaceState({}, document.title, url.pathname)
  }
}

const ROLE_PRIORITY = ['External Auditor', 'admin', 'merchant', 'customer'] as const

function normalizeRoles(tokenParsed: any): string[] {
  try {
    const realmRoles: string[] = tokenParsed?.realm_access?.roles ?? []
    const resourceAccess = tokenParsed?.resource_access ?? {}
    const resourceRoles: string[] = Object.values(resourceAccess).flatMap((value: any) => value?.roles ?? [])
    const collected = new Set<string>([...realmRoles, ...resourceRoles])

    const prioritized: string[] = []
    for (const role of ROLE_PRIORITY) {
      if (collected.has(role)) prioritized.push(role)
    }

    const extras = Array.from(collected).filter(role => !prioritized.includes(role)).sort()
    return [...prioritized, ...extras]
  } catch {
    return []
  }
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [keycloak, setKeycloak] = useState<KeycloakClient | null>(null)
  const [isAuthenticated, setAuthenticated] = useState(false)
  const [initializing, setInitializing] = useState(true)
  const [token, setToken] = useState<string | null>(null)
  const [roles, setRoles] = useState<string[]>([])
  const didInit = useRef(false)

  useEffect(() => {
    if (didInit.current) return
    didInit.current = true

    // Wrap initialization in an async IIFE so we can poll briefly for a
    // runtime `/config.js` in case the browser fetch is slightly delayed.
    // This prevents a race where the app initializes before the injected
    // config file has executed and produces empty values.
    ;(async () => {
      const sleep = (ms: number) => new Promise(res => setTimeout(res, ms))

      // Try to read runtime config immediately, but retry for a short
      // period (max ~2s) if values are empty. This is conservative and
      // avoids spurious "missing configuration" errors caused by timing.
      let cfg = getAppConfig()
      const isEmptyCfg = (c: any) => !c || !c.KEYCLOAK_URL || !c.KEYCLOAK_REALM || !c.KEYCLOAK_CLIENT_ID
      let attempts = 0
      while (isEmptyCfg(cfg) && attempts < 20) {
        await sleep(100)
        cfg = getAppConfig()
        attempts += 1
      }
    // If the required values are missing, avoid constructing Keycloak which
    // throws an uncaught error in the bundle. Instead log an explicit error
    // and continue with the app in an unauthenticated state so the UI can
    // show a helpful message rather than crashing entirely.
    if (!cfg?.KEYCLOAK_URL || !cfg?.KEYCLOAK_REALM || !cfg?.KEYCLOAK_CLIENT_ID) {
      // Helpful debugging output for developers and CI
      // eslint-disable-next-line no-console
      console.error('AuthProvider: missing KEYCLOAK configuration. Ensure /config.js or Vite env variables provide KEYCLOAK_URL, KEYCLOAK_REALM, and KEYCLOAK_CLIENT_ID.', {
        KEYCLOAK_URL: cfg?.KEYCLOAK_URL,
        KEYCLOAK_REALM: cfg?.KEYCLOAK_REALM,
        KEYCLOAK_CLIENT_ID: cfg?.KEYCLOAK_CLIENT_ID,
      })
      // Don't attempt to initialize Keycloak; mark initialization complete.
      setInitializing(false)
      return
    }

      const config: KeycloakConfig = {
        url: cfg.KEYCLOAK_URL,
        realm: cfg.KEYCLOAK_REALM,
        clientId: cfg.KEYCLOAK_CLIENT_ID,
      }
    let kc: KeycloakClient | null = null
    try {
      kc = new Keycloak(config)
    } catch (err) {
      // If Keycloak constructor throws (e.g. invalid config), log and bail out
      // so the app does not crash with an uncaught exception.
      // eslint-disable-next-line no-console
      console.error('Failed to construct Keycloak client with config', config, err)
      setInitializing(false)
      return
    }

    const initOptions: KeycloakInitOptions = {
      onLoad: 'login-required',
      checkLoginIframe: false,
      pkceMethod: 'S256',
      responseMode: 'query',
      redirectUri: window.location.href.split('#')[0],
      silentCheckSsoRedirectUri: `${window.location.origin}/silent-check-sso.html`,
    }

      kc.init(initOptions)
        .then((auth) => {
        setKeycloak(kc)
        setAuthenticated(auth)
        setToken(kc.token ?? null)
        setRoles(normalizeRoles(kc.tokenParsed))

        kc.onAuthSuccess = () => {
          setAuthenticated(true)
          setToken(kc.token ?? null)
          setRoles(normalizeRoles(kc.tokenParsed))
        }
        kc.onTokenExpired = async () => {
          try {
            const refreshed = await kc.updateToken(30)
            if (refreshed && kc.token) {
              setToken(kc.token)
              setRoles(normalizeRoles(kc.tokenParsed))
            }
          } catch {
            setAuthenticated(false)
            setToken(null)
            setRoles([])
          }
        }
        })
        .finally(() => {
          cleanupOAuthParams()
          setInitializing(false)
        })
    })()
  }, [])

  const value = useMemo<AuthContextValue>(() => ({
    keycloak,
    isAuthenticated,
    initializing,
    token,
    roles,
    login: () => keycloak?.login(),
    logout: () => keycloak?.logout(),
    refreshToken: async () => {
      if (!keycloak) return null
      try {
        const refreshed = await keycloak.updateToken(30)
        if (refreshed && keycloak.token) {
          setToken(keycloak.token)
          setRoles(normalizeRoles(keycloak.tokenParsed))
          return keycloak.token
        }
        if (keycloak.token) {
          setRoles(normalizeRoles(keycloak.tokenParsed))
        }
        return keycloak.token ?? null
      } catch {
        return null
      }
    },
    hasRole: (role: string) => roles.includes(role),
  }), [keycloak, isAuthenticated, initializing, token, roles])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}

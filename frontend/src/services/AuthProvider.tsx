import React, { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react'
import Keycloak from 'keycloak-js'
import type { KeycloakConfig, KeycloakInitOptions } from 'keycloak-js'
import { APP_CFG } from '../lib/config'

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

    const config: KeycloakConfig = {
      url: APP_CFG.KEYCLOAK_URL,
      realm: APP_CFG.KEYCLOAK_REALM,
      clientId: APP_CFG.KEYCLOAK_CLIENT_ID,
    }
    const kc = new Keycloak(config)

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

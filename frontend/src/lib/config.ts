// Prefer runtime config (from /config.js). Fallback to Vite env for local dev.
type Cfg = {
  KEYCLOAK_URL: string
  KEYCLOAK_REALM: string
  KEYCLOAK_CLIENT_ID: string
  BACKEND_URL: string
}
// Export a runtime getter so consumers read the live `window.__APP_CONFIG__`
// (which may be injected at container startup) instead of capturing the
// value at module evaluation time. This avoids a timing issue where the
// app bundle loads before `/config.js` has set the global.
export const getAppConfig = (): Cfg => {
  const w = window as any
  return (
    w.__APP_CONFIG__ ?? {
      KEYCLOAK_URL: (import.meta.env.VITE_KEYCLOAK_URL as string) ?? '',
      KEYCLOAK_REALM: (import.meta.env.VITE_KEYCLOAK_REALM as string) ?? '',
      KEYCLOAK_CLIENT_ID: (import.meta.env.VITE_KEYCLOAK_CLIENT_ID as string) ?? '',
      BACKEND_URL: (import.meta.env.VITE_BACKEND_URL as string) ?? '',
    }
  )
}

// Backwards-compatible alias (for any code that expects APP_CFG constant)
// Provide an object-like proxy so existing code that reads `APP_CFG.FOO`
// continues to work while still resolving values at runtime. The proxy
// forwards property reads to the live `getAppConfig()` result.
const proxy = new Proxy(
  {},
  {
    get(_target, prop: string) {
      const cfg = getAppConfig() as any
      return cfg[prop]
    },
    // make Object.keys(APP_CFG) and similar work reasonably
    ownKeys() {
      return Object.keys(getAppConfig())
    },
    getOwnPropertyDescriptor(_target, prop: string) {
      return { configurable: true, enumerable: true, value: (getAppConfig() as any)[prop] }
    },
  }
)

export const APP_CFG = proxy as Cfg

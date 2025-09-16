// Prefer runtime config (from /config.js). Fallback to Vite env for local dev.
type Cfg = {
  KEYCLOAK_URL: string
  KEYCLOAK_REALM: string
  KEYCLOAK_CLIENT_ID: string
  BACKEND_URL: string
}
const w = window as any
export const APP_CFG: Cfg = w.__APP_CONFIG__ ?? {
  KEYCLOAK_URL: import.meta.env.VITE_KEYCLOAK_URL,
  KEYCLOAK_REALM: import.meta.env.VITE_KEYCLOAK_REALM,
  KEYCLOAK_CLIENT_ID: import.meta.env.VITE_KEYCLOAK_CLIENT_ID,
  BACKEND_URL: import.meta.env.VITE_BACKEND_URL,
}

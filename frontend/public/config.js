// Runtime config for production build. This file is used by the app when
// the container is started and can be replaced by your deployment pipeline.
// The project includes `config.template.js` (used for envsubst in containers).
// During CI/build we provide a safe default so Vite can resolve /config.js.

// Defaults are intentionally benign; your container entrypoint may replace
// this file with an envsubst'd version that fills the real values.
window.__APP_CONFIG__ = {
  KEYCLOAK_URL: "http://localhost:8080",
  KEYCLOAK_REALM: "wallet-realm",
  KEYCLOAK_CLIENT_ID: "wallet-frontend",
  BACKEND_URL: "http://localhost:8000"
};

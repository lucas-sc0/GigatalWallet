// Filled at container start via envsubst → becomes /config.js
window.__APP_CONFIG__ = {
  KEYCLOAK_URL: "${KEYCLOAK_URL}",
  KEYCLOAK_REALM: "${KEYCLOAK_REALM}",
  KEYCLOAK_CLIENT_ID: "${KEYCLOAK_CLIENT_ID}",
  BACKEND_URL: "${BACKEND_URL}"
};

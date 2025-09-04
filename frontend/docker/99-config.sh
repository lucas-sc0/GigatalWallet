#!/bin/sh
set -e

# Fail early if required envs are missing (helpful in CI)
: "${KEYCLOAK_URL:?Missing KEYCLOAK_URL}"
: "${KEYCLOAK_REALM:?Missing KEYCLOAK_REALM}"
: "${KEYCLOAK_CLIENT_ID:?Missing KEYCLOAK_CLIENT_ID}"
: "${BACKEND_URL:?Missing BACKEND_URL}"

# Generate /config.js from the template using env vars
envsubst '${KEYCLOAK_URL} ${KEYCLOAK_REALM} ${KEYCLOAK_CLIENT_ID} ${BACKEND_URL}' \
  < /usr/share/nginx/html/config.template.js \
  > /usr/share/nginx/html/config.js

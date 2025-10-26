# --- build stage ---
FROM node:20-slim AS build
WORKDIR /app
COPY package*.json ./
# IMPORTANT: install with dev deps
RUN npm ci --production=false
# (equivalent to: npm ci --omit=dev=false)
COPY . .
RUN npm run build

# --- runtime stage ---
# Use a smaller Alpine-based runtime image to reduce the number of OS packages
# in the final image surface. Alpine images are substantially smaller and often
# yield fewer distribution-level CVEs in scanners (but note scanners may still
# report issues — we'll re-run Trivy after this change and iterate if needed).
FROM nginx:alpine
# Install gettext (provides envsubst) and ca-certificates. Keep packages minimal
# and use apk's --no-cache to avoid persistent caches in the image.
# Install gettext (provides envsubst) and ca-certificates. Also ensure the
# system pcre2 package is upgraded to the latest patch available in the
# Alpine repositories to address CVEs such as CVE-2025-58050. We keep the
# change minimal: request the pcre2 package explicitly so the package index
# resolves to the patched version when the image is built in CI.
RUN apk update \
	&& apk add --no-cache gettext ca-certificates pcre2 \
	&& rm -rf /var/cache/apk/*
# copy build output
COPY --from=build /app/dist /usr/share/nginx/html
# nginx for SPA
COPY nginx.conf /etc/nginx/conf.d/default.conf
# runtime config template
COPY public/config.template.js /usr/share/nginx/html/config.template.js
# entrypoint script
COPY docker/99-config.sh /docker-entrypoint.d/99-config.sh
# normalize line endings (in case of CRLF on Windows) and make executable
RUN sed -i 's/\r$//' /docker-entrypoint.d/99-config.sh && chmod +x /docker-entrypoint.d/99-config.sh
EXPOSE 80

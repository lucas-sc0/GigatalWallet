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
FROM nginx:stable
# Use Debian-based nginx runtime (stable-slim) to avoid the Alpine pcre2
# CVE surface observed by Trivy. Install minimal packages (gettext-base for
# envsubst and ca-certificates) using apt, then clean apt lists. This reduces
# the likelihood of an Alpine-specific pcre2 finding while keeping the image
# small and reproducible.
RUN apt-get update \
	&& apt-get install -y --no-install-recommends gettext-base ca-certificates \
	&& rm -rf /var/lib/apt/lists/*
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

# Ensure the runtime config template is processed at container start and then
# start nginx in the foreground. The official nginx image does not execute
# scripts in /docker-entrypoint.d automatically, so we run the script here
# and then start nginx. This guarantees /config.js exists and is available
# before the SPA is served (prevents runtime crashes due to missing config).
CMD ["/bin/sh", "-c", "/docker-entrypoint.d/99-config.sh && nginx -g 'daemon off;'"]

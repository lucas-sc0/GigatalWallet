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
FROM nginx:stable
# Install gettext (used by entrypoint template interpolation). On Debian-based images
# the package providing the envsubst binary is gettext-base or gettext.
RUN apt-get update && \
	apt-get install -y --no-install-recommends gettext-base && \
	rm -rf /var/lib/apt/lists/*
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

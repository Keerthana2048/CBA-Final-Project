# Web tier: builds the React app (01_Frontend) and serves it with Caddy, which also
# reverse-proxies /api, /docs and /health to the backend and gets an HTTPS certificate.
# Built by docker-compose.yml with context ../01_Frontend and an extra context "cloud" = this folder.

# ---- 1. build the static site ----
FROM node:22-slim AS build
WORKDIR /src
# Only the files the build needs (01_Frontend/node_modules from Git is ignored on purpose).
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html vite.config.js ./
COPY src ./src
RUN npm run build

# ---- 2. serve it ----
FROM caddy:2-alpine
COPY --from=cloud Caddyfile /etc/caddy/Caddyfile
COPY --from=build /src/dist /srv
EXPOSE 80 443

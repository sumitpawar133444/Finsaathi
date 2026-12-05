# Saathi website, production image. Build from the repo root (it reads the mobile app's shared strings and the
# synthetic sample letter):
#   docker build -f apps/website/Dockerfile -t saathi-website .
#   make docker-website
# Runs nginx as a non-root user on :8080 and proxies /api to SAATHI_API_UPSTREAM (default http://saathi-api:8200) and
# /ws/voice to SAATHI_VOICE_UPSTREAM, the voice gateway (scheme, host and port only). Its default resolves anywhere,
# because nginx won't start if an upstream host is unknown; the Docker stack points it at the voice-gateway service.

FROM node:24-slim AS build
WORKDIR /repo
COPY package.json package-lock.json ./
COPY services/api/package.json services/api/package.json
COPY apps/web/package.json apps/web/package.json
COPY apps/website/package.json apps/website/package.json
RUN npm ci --workspace apps/website --include-workspace-root=false
COPY apps/mobile/lib/l10n apps/mobile/lib/l10n
# The type check covers the website's tests, which import these synthetic API fixtures.
COPY apps/mobile/test/fixtures/api apps/mobile/test/fixtures/api
COPY data/samples data/samples
COPY apps/website apps/website
ARG VITE_SAATHI_DEMO_TOOLS=false
ARG VITE_SAATHI_HELPLINE=
ARG VITE_SAATHI_GRIEVANCE_EMAIL=
ARG VITE_SAATHI_ANDROID_URL=
ARG VITE_SAATHI_IOS_URL=
# The public origin, e.g. https://saathi.example.in: link previews need absolute og:image and canonical URLs.
ARG VITE_SITE_URL=
# The API's public origin, only where the /api proxy cannot carry WebSockets (nginx here can: leave it empty).
ARG VITE_SAATHI_API_ORIGIN=
ENV VITE_SAATHI_DEMO_TOOLS=$VITE_SAATHI_DEMO_TOOLS \
    VITE_SAATHI_HELPLINE=$VITE_SAATHI_HELPLINE \
    VITE_SAATHI_GRIEVANCE_EMAIL=$VITE_SAATHI_GRIEVANCE_EMAIL \
    VITE_SAATHI_ANDROID_URL=$VITE_SAATHI_ANDROID_URL \
    VITE_SAATHI_IOS_URL=$VITE_SAATHI_IOS_URL \
    VITE_SITE_URL=$VITE_SITE_URL \
    VITE_SAATHI_API_ORIGIN=$VITE_SAATHI_API_ORIGIN
RUN npm run build --workspace apps/website && find apps/website/dist -name '*.map' -delete

FROM nginxinc/nginx-unprivileged:1.29-alpine AS runtime
ENV SAATHI_API_UPSTREAM=http://saathi-api:8200 \
    SAATHI_VOICE_UPSTREAM=http://127.0.0.1:8400 \
    NGINX_ENVSUBST_FILTER=SAATHI_
COPY apps/website/nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /repo/apps/website/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1

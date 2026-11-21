# Single-container demo build: Express serves the API and the built React app on one port.
# The same image runs the standalone mock partner MCP servers (`npm run mcp`) in infra/docker-compose.yml.
FROM node:24-slim

WORKDIR /app
ENV NODE_ENV=production

COPY package.json package-lock.json ./
COPY services/api/package.json services/api/package.json
COPY apps/web/package.json apps/web/package.json
# Dev dependencies are needed: the server runs TypeScript through tsx, and Vite builds the frontend.
RUN npm ci --include=dev

COPY . .
# Saved state goes in /app/var so a volume there never hides the fixtures shipped in /app/data/fixtures.
RUN npm run build && rm -f .env && mkdir -p /app/var && chown -R node:node /app/var

ENV HOST=0.0.0.0 \
    PORT=8000 \
    SAATHI_DB_PATH=/app/var/saathi.sqlite3
EXPOSE 8000
USER node
CMD ["npm", "start"]

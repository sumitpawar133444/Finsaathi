// Standalone host for the simulated partner MCP servers (no Saathi API, no web app). The API reaches them
// as remote partners when MCP_URL_<SERVER> points here, exactly as it would reach a real partner.
import express from 'express';
import { settings } from './config';
import { CONTRACT_NAMES, PARTNER_SERVERS } from './mcp/servers';
import { mcpRouter } from './routes/mcp';

const app = express();
app.disable('x-powered-by');
app.use(express.json({ limit: '100kb' }));
app.get('/health', (_req, res) => {
  res.json({ status: 'ok', servers: PARTNER_SERVERS.map((server) => ({ server, contract: CONTRACT_NAMES[server] })) });
});
app.use(mcpRouter);

const server = app.listen(settings.port, settings.host, (error?: Error) => {
  if (error) {
    console.error(`[saathi-mcp] Could not start on ${settings.host}:${settings.port}: ${error.message}`);
    process.exit(1);
  }
  console.log(`[saathi-mcp] Mock partner MCP servers on http://${settings.host}:${settings.port}/mcp/{${PARTNER_SERVERS.join(',')}}`);
  if (settings.mcpPartnerTokenGenerated) {
    console.warn('[saathi-mcp] MCP_PARTNER_TOKEN is unset; using a random token, so no gateway can connect.');
  }
});

function shutdown(signal: string): void {
  console.log(`[saathi-mcp] ${signal} received; closing the server.`);
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 10_000).unref();
}
process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));

import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { loadEnv, type Plugin } from 'vite';
import { defineConfig } from 'vitest/config';

/** Design system §3: preload the display font (Anek Latin, src/assets/fonts) so headlines render without a swap. */
function preloadDisplayFont(): Plugin {
  return {
    name: 'saathi-preload-display-font',
    apply: 'build',
    transformIndexHtml: {
      order: 'post',
      handler(_html, ctx) {
        const font = Object.keys(ctx.bundle ?? {}).find((file) => /\/anek-latin-[^/]*\.woff2$/.test(file));
        if (!font) return [];
        const attrs = { rel: 'preload', as: 'font', type: 'font/woff2', href: `/${font}`, crossorigin: '' };
        return [{ tag: 'link', attrs, injectTo: 'head' }];
      },
    },
  };
}

/** Public pages, for the sitemap. Everything under /app and /signin is private and kept out of search. */
const PUBLIC_PAGES = ['/', '/privacy'];

/**
 * Design system §11: absolute canonical and Open Graph URLs (from VITE_SITE_URL, the public origin), plus robots.txt
 * and sitemap.xml. Without VITE_SITE_URL the URLs stay relative and there is no sitemap; link previews need it set.
 */
function siteMeta(siteUrl: string): Plugin {
  const origin = siteUrl.replace(/\/+$/, '');
  return {
    name: 'saathi-site-meta',
    transformIndexHtml: (html) => html.replaceAll('__SITE_URL__', origin),
    generateBundle() {
      if (this.environment.config.consumer !== 'client') return;
      const robots = ['User-agent: *', 'Allow: /$', 'Allow: /privacy', 'Disallow: /app', 'Disallow: /signin', 'Disallow: /login', 'Disallow: /api'];
      if (origin) {
        robots.push('', `Sitemap: ${origin}/sitemap.xml`);
        const urls = PUBLIC_PAGES.map((page) => `  <url><loc>${origin}${page}</loc></url>`).join('\n');
        this.emitFile({
          type: 'asset',
          fileName: 'sitemap.xml',
          source: `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`,
        });
      } else {
        this.warn('VITE_SITE_URL is not set: Open Graph and canonical URLs are relative and no sitemap is written.');
      }
      this.emitFile({ type: 'asset', fileName: 'robots.txt', source: `${robots.join('\n')}\n` });
    },
  };
}

// The website talks to the 2.0 API on the same origin under /api (here a dev proxy, in production nginx), so the
// refresh cookie stays first-party and no CORS is needed. Live voice goes to the voice gateway at /ws/voice.
const api = process.env.SAATHI_API_URL ?? 'http://127.0.0.1:8200';
const voice = process.env.SAATHI_VOICE_URL ?? 'http://127.0.0.1:8400';
const proxy = {
  '/api': { target: api, ws: true, rewrite: (path: string) => path.replace(/^\/api/, '') },
  '/ws/voice': { target: voice, ws: true },
};

export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwindcss(), preloadDisplayFont(), siteMeta(loadEnv(mode, process.cwd(), 'VITE_').VITE_SITE_URL ?? '')],
  server: { port: 5180, strictPort: true, proxy },
  preview: { port: 5180, strictPort: true, proxy },
  build: { sourcemap: 'hidden', target: 'es2022' },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
    restoreMocks: true,
  },
}));

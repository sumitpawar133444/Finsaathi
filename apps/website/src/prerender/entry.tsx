import { prerender } from 'react-dom/static';
import { createMemoryRouter, RouterProvider } from 'react-router';

import { makeQueryClient, Providers, routes } from '../App';

/** Public pages that are HTML before (and without) JavaScript: the landing page and log in (design system §11). */
export const PRERENDERED = ['/', '/login'] as const;

/**
 * Renders a public page to HTML at build time (scripts/prerender.mjs), in English, waiting for lazy pages to load.
 * The browser hydrates it with `<App hydrating />`, whose first render is also English, then switches to the
 * visitor's saved language.
 */
export async function render(path: string): Promise<string> {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  const { prelude } = await prerender(
    <Providers client={makeQueryClient()} startLocale="en">
      <RouterProvider router={router} />
    </Providers>,
  );
  return new Response(prelude).text();
}

import './styles.css';

import { StrictMode } from 'react';
import { createRoot, hydrateRoot } from 'react-dom/client';

import { App } from './App';
import { initialLocale } from './i18n/I18nProvider';
import { loadMessages } from './i18n/messages';

const root = document.getElementById('root')!;

// "/" arrives prerendered in English (scripts/prerender.mjs) and switches language once hydrated. A server that
// falls back to that file for other paths would hand us the landing markup on a deep link, so only hydrate when it
// was rendered for this path.
if (root.dataset.prerendered === window.location.pathname) {
  hydrateRoot(
    root,
    <StrictMode>
      <App hydrating />
    </StrictMode>,
  );
} else {
  // Fetch the visitor's language first, so the page doesn't flash English.
  void loadMessages(initialLocale())
    .catch(() => undefined)
    .then(() => {
      root.replaceChildren();
      createRoot(root).render(
        <StrictMode>
          <App />
        </StrictMode>,
      );
    });
}

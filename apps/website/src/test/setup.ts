import '@testing-library/jest-dom/vitest';

import { cleanup, configure } from '@testing-library/react';
import { afterEach, beforeEach, vi } from 'vitest';

import { setAccessToken } from '../api/client';
import { loadMessages } from '../i18n/messages';

await Promise.all([loadMessages('hi'), loadMessages('mr')]);

// The first page a test file opens loads its lazy route chunk, which can take over a second while files run in parallel.
configure({ asyncUtilTimeout: 3000 });

// jsdom has <dialog> but not its modal methods.
if (typeof HTMLDialogElement !== 'undefined' && !HTMLDialogElement.prototype.showModal) {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '');
  };
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    this.removeAttribute('open');
  };
}

if (!window.matchMedia) {
  window.matchMedia = (query: string) =>
    ({ matches: false, media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList;
}

window.scrollTo = () => {};

/** Never opens a connection: the live timeline is covered by the API's own tests. */
class FakeWebSocket {
  static OPEN = 1;
  readyState = 0;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  constructor(
    public url: string,
    public protocols?: string | string[],
  ) {}
  send() {}
  close() {}
}
vi.stubGlobal('WebSocket', FakeWebSocket);

// Tests run as a browser that has signed in before (the API's readable session hint), so the session restores
// through the faked POST /auth/refresh. The one test without it removes it.
beforeEach(() => {
  document.cookie = 'saathi_session=1; path=/';
});

afterEach(() => {
  cleanup();
  setAccessToken(null);
  localStorage.clear();
});

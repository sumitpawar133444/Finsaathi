import { useEffect, useRef } from 'react';

const SHARED_KEY = 'saathi.lastActive';
const ACTIVITY = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart', 'scroll'] as const;

function sharedLastActive(): number {
  try {
    return Number(localStorage.getItem(SHARED_KEY)) || 0;
  } catch {
    return 0;
  }
}

function shareLastActive(at: number): void {
  try {
    localStorage.setItem(SHARED_KEY, String(at));
  } catch {
    // Storage blocked: each tab times out on its own.
  }
}

/**
 * Calls `onIdle` once after `minutes` with no pointer, key or scroll activity in any open tab (design system §9).
 * Checks again when the tab comes back into view, so a laptop waking from sleep signs out straight away.
 */
export function useIdleSignOut(minutes: number, onIdle: () => void): void {
  const callback = useRef(onIdle);
  useEffect(() => {
    callback.current = onIdle;
  }, [onIdle]);

  useEffect(() => {
    const limit = minutes * 60_000;
    let last = Date.now();
    let fired = false;
    shareLastActive(last);

    const mark = () => {
      const now = Date.now();
      if (now - last < 1000) return;
      last = now;
      shareLastActive(now);
    };
    const check = () => {
      if (fired || Date.now() - Math.max(last, sharedLastActive()) < limit) return;
      fired = true;
      callback.current();
    };

    for (const name of ACTIVITY) window.addEventListener(name, mark, { passive: true });
    document.addEventListener('visibilitychange', check);
    const timer = window.setInterval(check, Math.min(30_000, Math.max(1000, limit / 4)));
    return () => {
      for (const name of ACTIVITY) window.removeEventListener(name, mark);
      document.removeEventListener('visibilitychange', check);
      window.clearInterval(timer);
    };
  }, [minutes]);
}

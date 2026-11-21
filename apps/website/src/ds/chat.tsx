// Conversation on the web case view (design system §10: ChatMessage). Plans never live in bubbles: they are
// Ledgers next to the conversation.

import { Check } from 'lucide-react';
import type { ReactNode } from 'react';

import { cx } from './core';

/** ChatMessage (§10): the user's words in ink on the right; Saathi's replies on surface with a hairline. */
export function ChatMessage({ from, children }: { from: 'me' | 'saathi'; children: ReactNode }) {
  return (
    <div
      className={cx(
        'max-w-[92%] rounded-2xl px-3.5 py-3 text-sm leading-[1.45]',
        from === 'me' ? 'ml-auto rounded-br-[4px] bg-ink text-white' : 'rounded-bl-[4px] border border-mist bg-surface text-ink',
      )}
    >
      {children}
    </div>
  );
}

/** A finished check inside a reply ("Read the hospital estimate"). */
export function StepMini({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-center gap-2 py-1 text-[13px] text-slate">
      <Check size={16} strokeWidth={2.4} className="shrink-0 text-green" aria-hidden />
      {children}
    </div>
  );
}

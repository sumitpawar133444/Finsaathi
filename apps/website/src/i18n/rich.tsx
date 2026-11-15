import { Fragment, type ReactNode } from 'react';

/**
 * Puts elements into the `{name}` slots of a translated sentence, e.g. links inside "By continuing you agree to the
 * {terms} and {privacy}." Translate with `t(key)` and no params, so the slots are left in place.
 */
export function rich(text: string, parts: Record<string, ReactNode>): ReactNode[] {
  return text
    .split(/\{(\w+)\}/)
    .map((piece, i) => <Fragment key={i}>{i % 2 === 1 ? (parts[piece] ?? `{${piece}}`) : piece}</Fragment>);
}

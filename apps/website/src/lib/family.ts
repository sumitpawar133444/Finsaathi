import type { FamilyMember } from '../api/types';

/** What to call the person whose Family Circle this is: "Baba", else their first name. */
export function ownerLabel(row: FamilyMember): string {
  return row.owner_alias ?? (row.owner?.name ?? '').split(' ')[0] ?? '';
}

/** Family Circles where the user holds `scope` right now. The API checks again on every call (AGENTS rule 5). */
export function canActFor(rows: FamilyMember[], scope = 'raise_claim'): FamilyMember[] {
  const now = Date.now();
  return rows.filter(
    (row) =>
      row.status === 'active' &&
      row.scopes.some((grant) => grant.scope === scope && (!grant.expires_at || new Date(grant.expires_at).getTime() > now)),
  );
}

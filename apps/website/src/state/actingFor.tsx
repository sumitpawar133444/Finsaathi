// "Acting for" (design system §9): whose emergency the app is working on — you, or a family member whose circle
// you belong to. It preselects the person for Money SOS and new appeals, narrows the case list to their cases, and
// shows as a night pill on case pages. The API checks the Family Circle scope on every call made for them (AGENTS
// rule 5); this is only a choice in the browser tab.

import { useQuery } from '@tanstack/react-query';
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';

import { api } from '../api/endpoints';
import type { FamilyMember } from '../api/types';
import { ownerLabel } from '../lib/family';

const STORAGE_KEY = 'saathi.actingFor';
export const ME = 'me';

interface ActingFor {
  /** "me", or the user id of the person whose circle it is. */
  selected: string;
  /** The circle row for `selected`, or null for "me". */
  person: FamilyMember | null;
  /** Everyone the user can act for now. */
  people: FamilyMember[];
  select: (id: string) => void;
}

const FALLBACK: ActingFor = { selected: ME, person: null, people: [], select: () => undefined };
const ActingForContext = createContext<ActingFor>(FALLBACK);

export function personId(row: FamilyMember): string {
  return row.owner?.user_id ?? row.id;
}

export function personLabel(row: FamilyMember): string {
  return ownerLabel(row) || row.relation;
}

function stored(): string {
  try {
    return sessionStorage.getItem(STORAGE_KEY) ?? ME;
  } catch {
    return ME;
  }
}

export function ActingForProvider({ children }: { children: ReactNode }) {
  const family = useQuery({ queryKey: ['family'], queryFn: api.family });
  const [wanted, setWanted] = useState(stored);

  const select = useCallback((id: string) => {
    setWanted(id);
    try {
      sessionStorage.setItem(STORAGE_KEY, id);
    } catch {
      // Not remembered; the choice still holds on this page.
    }
  }, []);

  const value = useMemo<ActingFor>(() => {
    const now = Date.now();
    const people = (family.data?.member_of ?? []).filter(
      (row) => row.status === 'active' && row.scopes.some((grant) => !grant.expires_at || new Date(grant.expires_at).getTime() > now),
    );
    const person = people.find((row) => personId(row) === wanted) ?? null;
    return { selected: person ? wanted : ME, person, people, select };
  }, [family.data, wanted, select]);

  return <ActingForContext.Provider value={value}>{children}</ActingForContext.Provider>;
}

export function useActingFor(): ActingFor {
  return useContext(ActingForContext);
}

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Lock, Siren, UserPlus, Users } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { api } from '../../api/endpoints';
import { GRANTABLE_SCOPES, type FamilyMember } from '../../api/types';
import { SectionTitle, StatusBadge } from '../../components/domain';
import { Dialog, useConfirm, useToast } from '../../components/feedback';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Input,
  LinkButton,
  PageHeader,
  SkeletonCards,
  Switch,
  errorMessage,
  useTitle,
} from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate } from '../../lib/format';
import { canActFor, ownerLabel } from '../../lib/family';

function useFamilyAction<T>(fn: (input: T) => Promise<unknown>, success?: string) {
  const { t } = useI18n();
  const notify = useToast();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['family'] });
      if (success) notify(success);
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
}

function activeScope(member: FamilyMember, scope: string): { on: boolean; expires: string | null } {
  const grant = member.scopes.find((item) => item.scope === scope);
  const live = !!grant && (!grant.expires_at || new Date(grant.expires_at).getTime() > Date.now());
  return { on: live, expires: grant?.expires_at ?? null };
}

function MemberCard({ member }: { member: FamilyMember }) {
  const { t, locale } = useI18n();
  const confirm = useConfirm();
  const [codeOpen, setCodeOpen] = useState(false);
  const [code, setCode] = useState('');
  const setScope = useFamilyAction(({ scope, on }: { scope: string; on: boolean }) => api.setScopes(member.id, { [scope]: on }));
  const accept = useFamilyAction((otp: string) => api.acceptInvite(member.id, otp), t('memberAdded'));
  const remove = useFamilyAction(() => api.removeMember(member.id), t('memberRemoved'));
  const name = member.name ?? member.relation;

  return (
    <Card as="li">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="grid size-11 place-items-center rounded-full bg-cyan/15 font-bold text-cyan-ink" aria-hidden>
            {name.charAt(0)}
          </div>
          <div>
            <p className="text-lg font-bold">{name}</p>
            <p className="text-sm text-muted">{member.relation}</p>
          </div>
        </div>
        <StatusBadge status={member.status} />
      </div>

      {member.status === 'invited' ? (
        <div className="mt-4 flex flex-col gap-3 rounded-xl bg-amber-soft p-4 text-amber-ink sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm font-semibold">{t('waitingToAccept')}</p>
          <Button size="sm" onClick={() => setCodeOpen(true)}>
            {t('acceptWithCode')}
          </Button>
        </div>
      ) : (
        <div className="mt-4 divide-y divide-line">
          {GRANTABLE_SCOPES.map((scope) => {
            const state = activeScope(member, scope);
            return (
              <Switch
                key={scope}
                checked={state.on}
                disabled={setScope.isPending || member.status !== 'active'}
                onChange={(on) => setScope.mutate({ scope, on })}
                label={t(`scope_${scope}`)}
                description={state.on && state.expires ? t('expiresOn', { date: formatDate(state.expires, locale) }) : undefined}
              />
            );
          })}
        </div>
      )}

      {member.status !== 'revoked' && (
        <div className="mt-4 flex justify-end">
          <Button
            variant="danger"
            size="sm"
            loading={remove.isPending}
            onClick={async () => {
              if (await confirm({ title: t('removeMember'), body: t('removeConfirm', { name }), confirmLabel: t('removeMember'), danger: true })) {
                remove.mutate(undefined);
              }
            }}
          >
            {t('removeMember')}
          </Button>
        </div>
      )}

      <Dialog
        open={codeOpen}
        onClose={() => setCodeOpen(false)}
        title={t('enterCodeFromPhone')}
        footer={
          <>
            <Button variant="secondary" onClick={() => setCodeOpen(false)}>
              {t('cancel')}
            </Button>
            <Button
              loading={accept.isPending}
              disabled={code.length !== 6}
              onClick={() => accept.mutate(code, { onSuccess: () => setCodeOpen(false) })}
            >
              {t('acceptWithCode')}
            </Button>
          </>
        }
      >
        <p className="mb-4 text-sm">{t('acceptCodeHint', { name })}</p>
        <Field label={t('otpTitle')}>
          {(props) => (
            <Input
              {...props}
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              className="tabular text-center text-xl tracking-[0.4em]"
              value={code}
              onChange={(event) => setCode(event.target.value.replace(/\D/g, '').slice(0, 6))}
            />
          )}
        </Field>
      </Dialog>
    </Card>
  );
}

function JoinDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useI18n();
  const [phone, setPhone] = useState('');
  const [relation, setRelation] = useState('');
  const [alias, setAlias] = useState('');
  const [error, setError] = useState<string | null>(null);
  const join = useFamilyAction(
    (body: { owner_phone: string; relation: string; owner_alias?: string }) => api.requestToJoin(body),
    t('requestSent'),
  );

  function submit(event: FormEvent) {
    event.preventDefault();
    const digits = phone.replace(/\D/g, '').slice(-10);
    if (digits.length !== 10) {
      setError(t('phoneInvalid'));
      return;
    }
    if (!relation.trim()) {
      setError(t('fieldRequired'));
      return;
    }
    setError(null);
    join.mutate(
      { owner_phone: `+91${digits}`, relation: relation.trim(), owner_alias: alias.trim() || undefined },
      { onSuccess: onClose },
    );
  }

  return (
    <Dialog open={open} onClose={onClose} title={t('askToJoin')}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <p className="text-sm text-muted">{t('askToJoinIntro')}</p>
        <Field label={t('ownerPhone')} error={error}>
          {(props) => <Input {...props} type="tel" inputMode="numeric" value={phone} onChange={(e) => setPhone(e.target.value)} autoFocus />}
        </Field>
        <Field label={t('relationLabel')}>
          {(props) => <Input {...props} value={relation} onChange={(e) => setRelation(e.target.value)} />}
        </Field>
        <Field label={t('aliasLabel')}>
          {(props) => <Input {...props} value={alias} onChange={(e) => setAlias(e.target.value)} />}
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" loading={join.isPending}>
            {t('sendRequest')}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export function Family() {
  const { t } = useI18n();
  useTitle(t('familyTitle'));
  const family = useQuery({ queryKey: ['family'], queryFn: api.family });
  const [joining, setJoining] = useState(false);
  const canHelp = new Set(canActFor(family.data?.member_of ?? []).map((row) => row.id));

  return (
    <div>
      <PageHeader
        title={t('familyTitle')}
        description={t('familyIntroBody')}
        actions={
          <Button icon={<UserPlus className="size-4" aria-hidden />} onClick={() => setJoining(true)}>
            {t('askToJoinShort')}
          </Button>
        }
      />
      <p className="mb-6 flex items-start gap-3 rounded-card bg-green-soft p-4 text-green-ink">
        <Lock className="mt-0.5 size-5 shrink-0" aria-hidden />
        {t('neverMoveMoney')}
      </p>

      {family.isPending ? (
        <SkeletonCards count={2} />
      ) : family.isError ? (
        <ErrorState error={family.error} onRetry={() => void family.refetch()} />
      ) : (
        <div className="grid gap-8 lg:grid-cols-2">
          <section>
            <SectionTitle>{t('myCircle')}</SectionTitle>
            {(family.data.my_circle?.members ?? []).length === 0 ? (
              <EmptyState icon={<Users />} title={t('noOneYet')}>
                {t('myCircleEmpty')}
              </EmptyState>
            ) : (
              <ul className="space-y-4">
                {family.data.my_circle!.members.map((member) => (
                  <MemberCard key={member.id} member={member} />
                ))}
              </ul>
            )}
          </section>
          <section>
            <SectionTitle>{t('memberOf')}</SectionTitle>
            {family.data.member_of.length === 0 ? (
              <EmptyState icon={<Users />} title={t('noOneYet')}>
                {t('memberOfEmpty')}
              </EmptyState>
            ) : (
              <ul className="space-y-4">
                {family.data.member_of.map((row) => (
                  <Card as="li" key={row.id}>
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <p className="text-lg font-bold">{ownerLabel(row)}</p>
                        <p className="text-sm text-muted">{row.owner?.name}</p>
                      </div>
                      <StatusBadge status={row.status} />
                    </div>
                    {row.status === 'invited' && <p className="mt-3 text-sm text-amber-ink">{t('waitingForOwner')}</p>}
                    <div className="mt-3 flex flex-wrap gap-2">
                      {row.scopes
                        .filter((grant) => !grant.expires_at || new Date(grant.expires_at).getTime() > Date.now())
                        .map((grant) => (
                          <Badge key={grant.scope} tone="info">
                            {t(`scope_${grant.scope}`)}
                          </Badge>
                        ))}
                    </div>
                    {canHelp.has(row.id) && row.owner && (
                      <LinkButton
                        to={`/app/sos?for=${row.owner.user_id}`}
                        variant="danger"
                        size="sm"
                        className="mt-4"
                        icon={<Siren className="size-4" aria-hidden />}
                      >
                        {t('sosFor', { name: ownerLabel(row) })}
                      </LinkButton>
                    )}
                  </Card>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
      <JoinDialog open={joining} onClose={() => setJoining(false)} />
    </div>
  );
}

import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router';

import { api } from '../../api/endpoints';
import { useLabel } from '../../components/domain';
import { Badge, useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { config } from '../../lib/config';

export function Privacy() {
  const { t } = useI18n();
  const label = useLabel();
  useTitle(t('privacyTitle'));
  const templates = useQuery({ queryKey: ['templates'], queryFn: api.consentTemplates });
  const sections = [1, 2, 3, 4, 5, 6].map((n) => [t(`privacyH${n}`), t(`privacyP${n}`)] as const);

  return (
    <article className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <Badge tone="warn">{t('privacyDraft')}</Badge>
      <h1 className="mt-4 text-3xl font-bold tracking-tight sm:text-4xl">{t('privacyTitle')}</h1>
      <p className="mt-4 text-lg text-muted">{t('privacyIntro')}</p>
      <div className="mt-10 space-y-8">
        {sections.map(([heading, body]) => (
          <section key={heading}>
            <h2 className="text-xl font-bold">{heading}</h2>
            <p className="mt-2 text-muted">{body}</p>
          </section>
        ))}
        <section>
          <h2 className="text-xl font-bold">{t('privacyPurposes')}</h2>
          <p className="mt-2 text-muted">{t('privacyPurposesIntro')}</p>
          <ul className="mt-4 space-y-3">
            {(templates.data ?? []).map((template) => (
              <li key={template.name} className="rounded-xl bg-card p-4">
                <p className="font-semibold">{template.title}</p>
                <p className="mt-1 text-sm text-muted">{template.purpose_text}</p>
                <p className="mt-2 text-xs text-muted">
                  {t('usedFor', { uses: template.used_by.map((use) => label('use_', use)).join(', ') })}
                </p>
              </li>
            ))}
          </ul>
        </section>
        <section>
          <h2 className="text-xl font-bold">{t('grievanceOfficer')}</h2>
          <p className="mt-2 text-muted">
            {config.grievanceEmail ? (
              <a className="font-semibold text-cyan-ink underline" href={`mailto:${config.grievanceEmail}`}>
                {config.grievanceEmail}
              </a>
            ) : (
              t('notSetUp')
            )}
          </p>
        </section>
      </div>
      <p className="mt-12 text-sm text-muted">
        <Link to="/" className="font-semibold text-cyan-ink">
          ← Saathi
        </Link>
      </p>
    </article>
  );
}

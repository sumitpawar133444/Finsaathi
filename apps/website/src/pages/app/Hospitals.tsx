import { useQuery } from '@tanstack/react-query';
import { Ambulance, Hospital, LocateFixed, MapPin, Navigation } from 'lucide-react';
import { useEffect, useState } from 'react';

import { api } from '../../api/endpoints';
import { Badge, Button, Card, EmptyState, ErrorState, Field, PageHeader, Select, SkeletonCards, useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { formatInr } from '../../lib/format';

/** About 100 m: enough to find nearby hospitals without sending an exact location. */
function rounded(value: number): number {
  return Math.round(value * 1000) / 1000;
}

export function Hospitals() {
  const { t } = useI18n();
  useTitle(t('cashlessHospitals'));
  const policies = useQuery({ queryKey: ['policies'], queryFn: api.policies });
  const [policyId, setPolicyId] = useState<string | null>(null);
  const [at, setAt] = useState<{ lat: number; lng: number } | undefined>();
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState<string | null>(null);

  useEffect(() => {
    if (!policyId && policies.data?.length) setPolicyId(policies.data[0].id);
  }, [policyId, policies.data]);

  const search = useQuery({
    queryKey: ['hospitals', policyId, at?.lat, at?.lng],
    queryFn: () => api.networkHospitals(policyId!, at),
    enabled: !!policyId,
  });

  function locate() {
    if (!navigator.geolocation) {
      setLocationError(t('locationUnavailable'));
      return;
    }
    setLocating(true);
    setLocationError(null);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setAt({ lat: rounded(position.coords.latitude), lng: rounded(position.coords.longitude) });
        setLocating(false);
      },
      () => {
        setLocationError(t('locationDenied'));
        setLocating(false);
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
    );
  }

  const policy = policies.data?.find((item) => item.id === policyId);
  const originCity = search.data?.origin.source.startsWith('city:') ? search.data.origin.source.slice(5) : null;

  return (
    <div>
      <PageHeader title={t('cashlessHospitals')} description={t('hospitalsIntro')} />
      {policies.isPending ? (
        <SkeletonCards count={2} />
      ) : policies.isError ? (
        <ErrorState error={policies.error} onRetry={() => void policies.refetch()} />
      ) : policies.data.length === 0 ? (
        <EmptyState icon={<Hospital />} title={t('noPolicies')} />
      ) : (
        <div className="space-y-6">
          <Card>
            <div className="grid gap-4 sm:grid-cols-[1fr_auto] sm:items-end">
              <Field label={t('policyLabel')}>
                {(props) => (
                  <Select {...props} value={policyId ?? ''} onChange={(event) => setPolicyId(event.target.value)}>
                    {policies.data.map((item) => (
                      <option key={item.id} value={item.id}>
                        {(item.mine ? t('myPolicy') : t('policyOf', { owner: item.owner_label })) +
                          ` · ${item.insurer} · ${item.policy_number_masked}`}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
              <Button variant="secondary" onClick={locate} loading={locating} icon={<LocateFixed className="size-4" aria-hidden />}>
                {at ? t('nearYou') : t('useMyLocation')}
              </Button>
            </div>
            {policy && <p className="mt-3 text-sm text-muted">{t('sumInsuredLine', { amount: formatInr(policy.sum_insured) })}</p>}
            {locationError && <p className="mt-2 text-sm text-red-ink">{locationError}</p>}
          </Card>

          {search.isPending ? (
            <SkeletonCards count={3} />
          ) : search.isError ? (
            <ErrorState error={search.error} onRetry={() => void search.refetch()} />
          ) : (
            <section>
              <p className="mb-3 flex items-center gap-2 text-sm text-muted">
                <MapPin className="size-4" aria-hidden />
                {originCity ? t('nearCityCentre', { city: originCity }) : t('nearYou')}
              </p>
              {search.data.hospitals.length === 0 ? (
                <EmptyState icon={<Hospital />} title={t('noHospitals')} />
              ) : (
                <ul className="grid gap-3 md:grid-cols-2">
                  {search.data.hospitals.map((hospital) => (
                    <Card as="li" key={hospital.id}>
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="text-lg font-bold">{hospital.name}</p>
                          <p className="text-sm text-muted">
                            {hospital.area} · {t('kmAway', { km: hospital.distance_km.toFixed(1) })}
                          </p>
                        </div>
                      </div>
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {hospital.cashless ? (
                          <Badge tone="good">{t('cashlessBadge')}</Badge>
                        ) : hospital.in_network ? (
                          <Badge tone="warn">{t('inNetworkPayClaim')}</Badge>
                        ) : (
                          <Badge>{t('notInNetwork')}</Badge>
                        )}
                        {hospital.emergency_24x7 && (
                          <Badge tone="bad">
                            <Ambulance className="size-3" aria-hidden />
                            {t('emergency247')}
                          </Badge>
                        )}
                      </div>
                      <a
                        href={`https://www.google.com/maps/dir/?api=1&destination=${hospital.lat},${hospital.lng}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-cyan-ink"
                      >
                        <Navigation className="size-4" aria-hidden />
                        {t('directions')}
                      </a>
                    </Card>
                  ))}
                </ul>
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
}

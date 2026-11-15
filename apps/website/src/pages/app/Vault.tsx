import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, Eye, FileText, FolderLock, ImageIcon, Lock, Share2, Trash2, Upload } from 'lucide-react';
import { useEffect, useState, type DragEvent, type FormEvent } from 'react';

import { api } from '../../api/endpoints';
import type { VaultDoc } from '../../api/types';
import { useLabel } from '../../components/domain';
import { Dialog, useConfirm, useToast } from '../../components/feedback';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Input,
  PageHeader,
  Select,
  SkeletonCards,
  cn,
  errorMessage,
  useTitle,
} from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatKb } from '../../lib/format';
import { ownerLabel } from '../../lib/family';

const DOC_TYPES = [
  'health_policy',
  'prescription',
  'discharge_summary',
  'estimate',
  'bill',
  'settlement_letter',
  'kyc_masked',
  'nominee_details',
  'other',
];
const ACCEPT = 'image/jpeg,image/png,application/pdf';

function useInvalidateVault() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: ['vault'] });
}

function UploadCard() {
  const { t } = useI18n();
  const label = useLabel();
  const notify = useToast();
  const invalidate = useInvalidateVault();
  const family = useQuery({ queryKey: ['family'], queryFn: api.family });
  const owners = (family.data?.member_of ?? []).filter((row) => row.status === 'active');
  const [file, setFile] = useState<File | null>(null);
  const [docType, setDocType] = useState('health_policy');
  const [title, setTitle] = useState('');
  const [owner, setOwner] = useState('me');
  const [dragging, setDragging] = useState(false);
  const upload = useMutation({
    mutationFn: () => api.uploadVault(file!, docType, title.trim() || undefined, owner === 'me' ? undefined : owner),
    onSuccess: () => {
      void invalidate();
      setFile(null);
      setTitle('');
      notify(t('documentAdded'));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) setFile(dropped);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (file) upload.mutate();
  }

  return (
    <Card>
      <form onSubmit={submit} className="space-y-4">
        <h2 className="text-lg font-bold">{t('addDocument')}</h2>
        <label
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={drop}
          className={cn(
            'flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-4 py-8 text-center transition-colors',
            dragging ? 'border-cyan-dark bg-cyan/10' : 'border-line hover:bg-card',
          )}
        >
          <Upload className="size-6 text-cyan-dark" aria-hidden />
          <span className="font-semibold">{file ? file.name : t('dropFile')}</span>
          <span className="text-xs text-muted">{t('fileTypes')}</span>
          <input type="file" accept={ACCEPT} className="sr-only" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('docTypeLabel')}>
            {(props) => (
              <Select {...props} value={docType} onChange={(event) => setDocType(event.target.value)}>
                {DOC_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {label('doc_', type)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t('docOwnerLabel')}>
            {(props) => (
              <Select {...props} value={owner} onChange={(event) => setOwner(event.target.value)}>
                <option value="me">{t('forMe')}</option>
                {owners.map((row) => (
                  <option key={row.id} value={row.owner?.user_id}>
                    {ownerLabel(row)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </div>
        <Field label={t('docTitleLabel')}>
          {(props) => <Input {...props} value={title} maxLength={120} onChange={(event) => setTitle(event.target.value)} />}
        </Field>
        <Button type="submit" className="w-full" loading={upload.isPending} disabled={!file}>
          {t('uploadEncrypted')}
        </Button>
      </form>
    </Card>
  );
}

function ShareDialog({ doc, onClose }: { doc: VaultDoc; onClose: () => void }) {
  const { t } = useI18n();
  const notify = useToast();
  const invalidate = useInvalidateVault();
  const family = useQuery({ queryKey: ['family'], queryFn: api.family });
  const members = (family.data?.my_circle?.members ?? []).filter((member) => member.status === 'active');
  const shared = new Set(doc.shared_with.map((share) => share.member_user_id));
  const toggle = useMutation({
    mutationFn: ({ userId, on }: { userId: string; on: boolean }) =>
      on ? api.shareVault(doc.id, userId) : api.unshareVault(doc.id, userId),
    onSuccess: () => void invalidate(),
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  return (
    <Dialog open onClose={onClose} title={t('shareWith')}>
      {members.length === 0 ? (
        <p className="text-muted">{t('noOneToShareWith')}</p>
      ) : (
        <ul className="divide-y divide-line">
          {members.map((member) => {
            const on = shared.has(member.user_id);
            return (
              <li key={member.id} className="flex items-center justify-between gap-3 py-3">
                <span>
                  <span className="block font-semibold">{member.name}</span>
                  <span className="text-sm text-muted">{member.relation}</span>
                </span>
                <Button
                  size="sm"
                  variant={on ? 'secondary' : 'primary'}
                  loading={toggle.isPending && toggle.variables?.userId === member.user_id}
                  onClick={() => toggle.mutate({ userId: member.user_id, on: !on })}
                >
                  {on ? t('stopSharing') : t('shareDocument')}
                </Button>
              </li>
            );
          })}
        </ul>
      )}
    </Dialog>
  );
}

function Preview({ doc, onClose }: { doc: VaultDoc; onClose: () => void }) {
  const { t } = useI18n();
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    let objectUrl: string | null = null;
    api
      .vaultContent(doc.id)
      .then((blob) => {
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      })
      .catch(setError);
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [doc.id]);
  const image = doc.content_type === 'image/jpeg' || doc.content_type === 'image/png';
  return (
    <Dialog
      open
      wide
      onClose={onClose}
      title={doc.title ?? doc.type_label ?? t('documentLabel')}
      footer={
        url && (
          <a href={url} download={doc.title ?? 'document'} className="inline-flex items-center gap-2 font-semibold text-cyan-ink">
            <Download className="size-4" aria-hidden />
            {t('download')}
          </a>
        )
      }
    >
      {error ? (
        <ErrorState error={error} />
      ) : !url ? (
        <div className="h-64 animate-pulse rounded-xl bg-card" />
      ) : image ? (
        <img src={url} alt={doc.title ?? ''} className="mx-auto max-h-[60vh] rounded-lg" />
      ) : (
        <object data={url} type="application/pdf" className="h-[60vh] w-full rounded-lg" aria-label={doc.title ?? ''}>
          <p className="text-muted">{t('pdfNoPreview')}</p>
        </object>
      )}
    </Dialog>
  );
}

export function Vault() {
  const { t, locale } = useI18n();
  const label = useLabel();
  const confirm = useConfirm();
  const notify = useToast();
  const invalidate = useInvalidateVault();
  useTitle(t('vaultTitle'));
  const docs = useQuery({ queryKey: ['vault'], queryFn: api.vault });
  const [filter, setFilter] = useState<'all' | 'mine' | 'shared'>('all');
  const [sharing, setSharing] = useState<VaultDoc | null>(null);
  const [viewing, setViewing] = useState<VaultDoc | null>(null);
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteVault(id),
    onSuccess: () => {
      void invalidate();
      notify(t('documentDeleted'));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const list = (docs.data ?? []).filter((doc) => filter === 'all' || (filter === 'mine' ? doc.mine : !doc.mine));

  return (
    <div>
      <PageHeader title={t('vaultTitle')} description={t('vaultIntroWeb')} />
      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <section>
          <div className="mb-4 flex gap-2" role="group" aria-label={t('filter')}>
            {(['all', 'mine', 'shared'] as const).map((value) => (
              <button
                key={value}
                type="button"
                aria-pressed={filter === value}
                onClick={() => setFilter(value)}
                className={cn(
                  'rounded-full px-3 py-1.5 text-sm font-semibold',
                  filter === value ? 'bg-navy text-white' : 'bg-white text-muted ring-1 ring-line',
                )}
              >
                {t(`vaultFilter_${value}`)}
              </button>
            ))}
          </div>
          {docs.isPending ? (
            <SkeletonCards count={2} />
          ) : docs.isError ? (
            <ErrorState error={docs.error} onRetry={() => void docs.refetch()} />
          ) : list.length === 0 ? (
            <EmptyState icon={<FolderLock />} title={t('noDocuments')}>
              {t('noDocumentsBody')}
            </EmptyState>
          ) : (
            <ul className="grid gap-4 sm:grid-cols-2">
              {list.map((doc) => {
                const image = doc.content_type?.startsWith('image/');
                const Icon = image ? ImageIcon : FileText;
                return (
                  <Card as="li" key={doc.id} className="flex flex-col">
                    <div className="flex items-start gap-3">
                      <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-cyan/10 text-cyan-ink">
                        <Icon className="size-5" aria-hidden />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="font-bold break-words">{doc.title ?? doc.type_label ?? label('doc_', doc.doc_type)}</p>
                        <p className="text-sm text-muted">
                          {doc.type_label ?? label('doc_', doc.doc_type)} · {formatKb(doc.size_bytes)} KB
                          {doc.created_at && ` · ${formatDate(doc.created_at, locale)}`}
                        </p>
                      </div>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {doc.mine ? (
                        doc.shared_with.length > 0 && (
                          <Badge tone="info">{t('sharedWithNames', { names: doc.shared_with.map((share) => share.name).join(', ') })}</Badge>
                        )
                      ) : (
                        <Badge tone="info">{t('sharedBy', { owner: doc.owner.label })}</Badge>
                      )}
                      <Badge>
                        <Lock className="size-3" aria-hidden />
                        {t('encrypted')}
                      </Badge>
                    </div>
                    <div className="mt-4 flex flex-1 items-end gap-1">
                      <Button variant="ghost" size="sm" onClick={() => setViewing(doc)} icon={<Eye className="size-4" aria-hidden />}>
                        {t('open')}
                      </Button>
                      {doc.mine && (
                        <>
                          <Button variant="ghost" size="sm" onClick={() => setSharing(doc)} icon={<Share2 className="size-4" aria-hidden />}>
                            {t('shareDocument')}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="ml-auto text-red-ink"
                            aria-label={t('deleteDocument')}
                            onClick={async () => {
                              const ok = await confirm({
                                title: t('deleteDocument'),
                                body: t('deleteDocConfirm'),
                                confirmLabel: t('deleteDocument'),
                                danger: true,
                              });
                              if (ok) remove.mutate(doc.id);
                            }}
                            icon={<Trash2 className="size-4" aria-hidden />}
                          />
                        </>
                      )}
                    </div>
                  </Card>
                );
              })}
            </ul>
          )}
        </section>
        <UploadCard />
      </div>
      {sharing && <ShareDialog doc={docs.data?.find((doc) => doc.id === sharing.id) ?? sharing} onClose={() => setSharing(null)} />}
      {viewing && <Preview doc={viewing} onClose={() => setViewing(null)} />}
    </div>
  );
}

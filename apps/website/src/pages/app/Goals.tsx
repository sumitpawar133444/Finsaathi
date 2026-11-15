// /app/goals: savings goals (M10, docs/V1_TO_V2_PARITY.md §5). Progress, what's left, the monthly need, the
// expected finish and on-track are the API's own (core/decision/goals.py), each with its source; this page adds
// nothing up (AGENTS rules 1 and 2). ?new=1&name=…&type=…&target_amount=…&target_date=… opens the form filled in
// (the Saathi chat's "Create this goal").

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CircleCheck, CircleAlert, EllipsisVertical, Pause, Pencil, Play, Plus, RotateCcw, Target, Trash2 } from 'lucide-react';
import { useEffect, useId, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router';

import { ApiError } from '../../api/client';
import { api } from '../../api/endpoints';
import { GOAL_PRIORITIES, GOAL_TYPES, type Goal, type GoalInput, type GoalPatch, type GoalPriority, type GoalStatus, type GoalType } from '../../api/types';
import { FactList, useLabel } from '../../components/domain';
import { Dialog, useConfirm, useToast } from '../../components/feedback';
import { GOALS_KEY, GoalProgress, goalIcon, useGoalTypeLabel } from '../../components/goalLook';
import { Button, Card, EmptyState, ErrorState, Field, Input, PageHeader, Select, SkeletonCards, errorMessage, useTitle } from '../../components/ui';
import { ActionMenu, IconTile, StatusPill, cx, ic, type ActionItem, type PillTone } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr, formatMonth } from '../../lib/format';

const STATUS_TONE: Record<string, PillTone> = { active: 'cyan', paused: 'slate', completed: 'green' };
const PREFILL_KEYS = ['name', 'type', 'target_amount', 'target_date', 'current_savings', 'monthly_contribution'] as const;

export function Goals() {
  const { t } = useI18n();
  useTitle(t('webGoalsTitle'));
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const notify = useToast();
  const [params, setParams] = useSearchParams();
  const [editor, setEditor] = useState<Editor | null>(null);
  const goals = useQuery({ queryKey: GOALS_KEY, queryFn: api.listGoals });

  useEffect(() => {
    if (params.get('new') !== '1') return;
    setEditor({ key: Date.now(), goal: null, initial: valuesFromParams(params), prefilled: PREFILL_KEYS.some((key) => params.has(key)) });
    setParams(
      (current) => {
        for (const key of ['new', ...PREFILL_KEYS]) current.delete(key);
        return current;
      },
      { replace: true },
    );
  }, [params, setParams]);

  const refresh = () => void queryClient.invalidateQueries({ queryKey: GOALS_KEY });

  const setStatus = useMutation({
    mutationFn: ({ goal, status }: { goal: Goal; status: GoalStatus }) => api.updateGoal(goal.id, { status }),
    onSuccess: (_saved, { goal, status }) => {
      refresh();
      const done: Record<GoalStatus, string> = {
        paused: 'webGoalsPausedToast',
        completed: 'webGoalsCompletedToast',
        active: goal.status === 'paused' ? 'webGoalsResumedToast' : 'webGoalsReopenedToast',
      };
      notify(t(done[status]));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  const remove = useMutation({
    mutationFn: (goal: Goal) => api.deleteGoal(goal.id),
    onSuccess: () => {
      refresh();
      notify(t('webGoalsDeletedToast'));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  async function askDelete(goal: Goal) {
    const ok = await confirm({
      title: t('webGoalsDeleteTitle'),
      body: t('webGoalsDeleteBody', { name: goal.name }),
      confirmLabel: t('webGoalsDeleteConfirm'),
      danger: true,
    });
    if (ok) remove.mutate(goal);
  }

  const openAdd = () => setEditor({ key: Date.now(), goal: null, initial: EMPTY, prefilled: false });
  const all = goals.data ?? [];
  const current = all.filter((goal) => goal.status !== 'completed');
  const completed = all.filter((goal) => goal.status === 'completed');
  const card = (goal: Goal) => (
    <GoalCard
      key={goal.id}
      goal={goal}
      onEdit={() => setEditor({ key: Date.now(), goal, initial: valuesFromGoal(goal), prefilled: false })}
      onStatus={(status) => setStatus.mutate({ goal, status })}
      onDelete={() => void askDelete(goal)}
    />
  );

  return (
    <div>
      <PageHeader
        title={t('webGoalsTitle')}
        description={t('webGoalsIntro')}
        actions={
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={openAdd}>
            {t('webGoalsAdd')}
          </Button>
        }
      />

      {goals.isPending ? (
        <SkeletonCards count={2} />
      ) : goals.isError ? (
        <ErrorState error={goals.error} onRetry={() => void goals.refetch()} />
      ) : all.length === 0 ? (
        <EmptyState icon={<Target />} title={t('webGoalsEmptyTitle')}>
          <p>{t('webGoalsEmptyBody')}</p>
          <Button className="mt-4" icon={<Plus className="size-4" aria-hidden />} onClick={openAdd}>
            {t('webGoalsAdd')}
          </Button>
        </EmptyState>
      ) : (
        <div className="space-y-8">
          {current.length > 0 ? (
            <ul aria-label={t('webGoalsYourGoals')} className="grid gap-4 lg:grid-cols-2">
              {current.map(card)}
            </ul>
          ) : (
            <p className="text-muted">{t('webGoalsNoActive')}</p>
          )}
          {completed.length > 0 && (
            <details className="rounded-card bg-white p-5 ring-1 ring-line">
              <summary className="cursor-pointer font-semibold">{t('webGoalsCompleted', { count: completed.length })}</summary>
              <ul aria-label={t('webGoalsCompletedList')} className="mt-4 grid gap-4 lg:grid-cols-2">
                {completed.map(card)}
              </ul>
            </details>
          )}
        </div>
      )}

      {editor && (
        <GoalDialog
          key={editor.key}
          editor={editor}
          onClose={() => setEditor(null)}
          onSaved={(added) => {
            setEditor(null);
            refresh();
            notify(t(added ? 'webGoalsAddedToast' : 'webGoalsSavedToast'));
          }}
        />
      )}
    </div>
  );
}

// --- a goal -----------------------------------------------------------------------------------------------------

function GoalCard({
  goal,
  onEdit,
  onStatus,
  onDelete,
}: {
  goal: Goal;
  onEdit: () => void;
  onStatus: (status: GoalStatus) => void;
  onDelete: () => void;
}) {
  const { t, locale } = useI18n();
  const label = useLabel();
  const typeLabel = useGoalTypeLabel();
  const Icon = goalIcon(goal.type);
  const actions: ActionItem[] = [
    { label: t('webGoalsEdit'), icon: Pencil, onSelect: onEdit },
    ...(goal.status === 'active' ? [{ label: t('webGoalsPause'), icon: Pause, onSelect: () => onStatus('paused') }] : []),
    ...(goal.status === 'paused' ? [{ label: t('webGoalsResume'), icon: Play, onSelect: () => onStatus('active') }] : []),
    goal.status === 'completed'
      ? { label: t('webGoalsReopen'), icon: RotateCcw, onSelect: () => onStatus('active') }
      : { label: t('webGoalsComplete'), icon: CircleCheck, onSelect: () => onStatus('completed') },
    { label: t('webGoalsDelete'), icon: Trash2, onSelect: onDelete, danger: true },
  ];
  return (
    <Card as="li" className="flex flex-col" aria-label={goal.name}>
      <div className="flex items-start gap-3">
        <IconTile tone={goal.status === 'completed' ? 'green' : 'cyan'}>
          <Icon {...ic} />
        </IconTile>
        <div className="min-w-0 flex-1">
          <h3 className="text-lg font-bold break-words">{goal.name}</h3>
          <p className="text-sm text-muted">
            {typeLabel(goal.type)} · {label('webGoalsPriorityTag_', goal.priority)}
          </p>
        </div>
        <StatusPill tone={STATUS_TONE[goal.status] ?? 'slate'}>{label('webGoalsStatus_', goal.status)}</StatusPill>
        <div className="-mt-1.5 -mr-2">
          <ActionMenu label={t('webGoalsActions', { name: goal.name })} icon={EllipsisVertical} items={actions} />
        </div>
      </div>

      <div className="mt-4">
        <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
          <span className="tabular">
            {t('webGoalsSavedOf', { saved: formatInr(goal.current_savings), target: formatInr(goal.target_amount) })}
          </span>
          <span className="tabular font-semibold">{t('webGoalsProgress', { pct: goal.progress_pct })}</span>
        </div>
        <GoalProgress goal={goal} />
      </div>

      <dl className="mt-4 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3 text-sm">
        <Figure label={t('webGoalsRemaining')} value={formatInr(goal.remaining)} />
        {goal.required_monthly !== null && (
          <Figure
            label={t('webGoalsRequired')}
            value={formatInr(goal.required_monthly)}
            note={goal.target_date ? t('webGoalsTargetBy', { month: formatMonth(goal.target_date, locale) }) : undefined}
          />
        )}
        {goal.expected_completion && <Figure label={t('webGoalsExpected')} value={formatDate(goal.expected_completion, locale)} />}
      </dl>

      <OnTrack goal={goal} />

      <details className="mt-4 text-sm">
        <summary className="cursor-pointer py-1 font-semibold text-cyan-ink">{t('webGoalsSources', { count: goal.facts.length })}</summary>
        <FactList facts={goal.facts} />
      </details>
    </Card>
  );
}

function Figure({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-xl bg-card p-3">
      <dt className="text-muted">{label}</dt>
      <dd className="tabular font-semibold">{value}</dd>
      {note && <dd className="text-xs text-muted">{note}</dd>}
    </div>
  );
}

function OnTrack({ goal }: { goal: Goal }) {
  const { t } = useI18n();
  if (goal.status === 'completed') return null;
  const amounts = { contribution: formatInr(goal.monthly_contribution), required: formatInr(goal.required_monthly) };
  const [text, tone] =
    goal.status === 'paused'
      ? [t('webGoalsPausedNote'), 'muted']
      : goal.on_track === true
        ? [t('webGoalsOnTrack', amounts), 'good']
        : goal.on_track === false
          ? [t('webGoalsBehind', amounts), 'warn']
          : goal.required_monthly === null
            ? [t('webGoalsNoTargetDate'), 'muted']
            : [t('webGoalsAddContribution'), 'muted'];
  const Icon = tone === 'good' ? CircleCheck : tone === 'warn' ? CircleAlert : null;
  return (
    <p
      className={cx(
        'mt-3 flex items-start gap-2 text-sm',
        tone === 'good' ? 'font-semibold text-green-ink' : tone === 'warn' ? 'font-semibold text-amber-ink' : 'text-muted',
      )}
    >
      {Icon && <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />}
      {text}
    </p>
  );
}

// --- add and edit -----------------------------------------------------------------------------------------------

interface Values {
  name: string;
  type: GoalType;
  target_amount: string;
  current_savings: string;
  monthly_contribution: string;
  /** "YYYY-MM", or empty for no target. */
  month: string;
  priority: GoalPriority;
}

type FieldKey = keyof Omit<Values, 'month'> | 'target_date';

interface Editor {
  key: number;
  goal: Goal | null;
  initial: Values;
  prefilled: boolean;
}

const EMPTY: Values = {
  name: '',
  type: 'custom',
  target_amount: '',
  current_savings: '',
  monthly_contribution: '',
  month: '',
  priority: 'medium',
};

const FIELD_KEYS: readonly FieldKey[] = [
  'name',
  'type',
  'target_amount',
  'current_savings',
  'monthly_contribution',
  'target_date',
  'priority',
];

function isType(value: string | null): value is GoalType {
  return (GOAL_TYPES as readonly string[]).includes(value ?? '');
}

function isPriority(value: string): value is GoalPriority {
  return (GOAL_PRIORITIES as readonly string[]).includes(value);
}

/** "150000.00" -> "150000" for the input; the text is otherwise left as sent. */
function forInput(amount: string | null | undefined): string {
  return (amount ?? '').replace(/\.0+$/, '');
}

function valuesFromParams(params: URLSearchParams): Values {
  const type = params.get('type');
  return {
    ...EMPTY,
    name: (params.get('name') ?? '').slice(0, 60),
    type: isType(type) ? type : EMPTY.type,
    target_amount: forInput(params.get('target_amount')),
    current_savings: forInput(params.get('current_savings')),
    monthly_contribution: forInput(params.get('monthly_contribution')),
    month: (params.get('target_date') ?? '').slice(0, 7),
  };
}

function valuesFromGoal(goal: Goal): Values {
  return {
    name: goal.name,
    type: isType(goal.type) ? goal.type : EMPTY.type,
    target_amount: forInput(goal.target_amount),
    current_savings: forInput(goal.current_savings),
    monthly_contribution: forInput(goal.monthly_contribution),
    month: (goal.target_date ?? '').slice(0, 7),
    priority: isPriority(goal.priority) ? goal.priority : EMPTY.priority,
  };
}

/** What was typed, without grouping commas, spaces or ₹; the server parses and checks it. */
function amountText(text: string): string {
  return text.replace(/[,\s₹]/g, '');
}

/** "2028-12" -> "2028-12-31": the API takes a date, and a target month means its last day. */
function monthEnd(month: string): string {
  const [year, mon] = month.split('-').map(Number);
  const last = new Date(Date.UTC(year, mon, 0)).getUTCDate();
  return `${month}-${String(last).padStart(2, '0')}`;
}

function createBody(values: Values): GoalInput {
  const body: GoalInput = {
    name: values.name.trim(),
    type: values.type,
    target_amount: amountText(values.target_amount),
    priority: values.priority,
  };
  if (values.current_savings.trim()) body.current_savings = amountText(values.current_savings);
  if (values.monthly_contribution.trim()) body.monthly_contribution = amountText(values.monthly_contribution);
  if (values.month) body.target_date = monthEnd(values.month);
  return body;
}

/** Only the fields that changed; clearing the monthly amount or the target month sends null. */
function patchBody(values: Values, initial: Values): GoalPatch {
  const patch: GoalPatch = {};
  if (values.name.trim() !== initial.name) patch.name = values.name.trim();
  if (values.type !== initial.type) patch.type = values.type;
  if (values.priority !== initial.priority) patch.priority = values.priority;
  if (amountText(values.target_amount) !== initial.target_amount) patch.target_amount = amountText(values.target_amount);
  const saved = amountText(values.current_savings) || '0';
  if (saved !== (initial.current_savings || '0')) patch.current_savings = saved;
  const monthly = amountText(values.monthly_contribution);
  if (monthly !== initial.monthly_contribution) patch.monthly_contribution = monthly || null;
  if (values.month !== initial.month) patch.target_date = values.month ? monthEnd(values.month) : null;
  return patch;
}

type Errors = Partial<Record<FieldKey, string>>;

// The API's own limit messages (the goal cap, a past target date) start with the field they are about.
const MESSAGE_FIELDS: Array<[RegExp, FieldKey]> = [
  [/^The target\b/i, 'target_amount'],
  [/^The amount saved/i, 'current_savings'],
  [/^The monthly contribution/i, 'monthly_contribution'],
  [/target date/i, 'target_date'],
];

/** A 422's errors by field (FastAPI's list, or one message), and anything that belongs to no field. */
function serverErrors(error: unknown, fallback: string): { fields: Errors; form: string | null } {
  if (!(error instanceof ApiError) || error.status !== 422) return { fields: {}, form: errorMessage(error, fallback) };
  const fields: Errors = {};
  const loose: string[] = [];
  const put = (message: string, field: FieldKey | undefined) => {
    if (field && !fields[field]) fields[field] = message;
    else if (!field) loose.push(message);
  };
  if (Array.isArray(error.detail)) {
    for (const item of error.detail as Array<{ loc?: unknown[]; msg?: unknown }>) {
      const message = String(item?.msg ?? '').replace(/^Value error, /, '');
      put(message, item?.loc?.find((part): part is FieldKey => FIELD_KEYS.includes(part as FieldKey)));
    }
  } else {
    put(error.message, MESSAGE_FIELDS.find(([pattern]) => pattern.test(error.message))?.[1]);
  }
  return { fields, form: loose.length > 0 ? loose.join(' ') : null };
}

function GoalDialog({ editor, onClose, onSaved }: { editor: Editor; onClose: () => void; onSaved: (added: boolean) => void }) {
  const { t } = useI18n();
  const label = useLabel();
  const typeLabel = useGoalTypeLabel();
  const formId = useId();
  const [values, setValues] = useState<Values>(editor.initial);
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const editing = editor.goal;

  const save = useMutation({
    mutationFn: async (): Promise<Goal | null> => {
      if (!editing) return api.createGoal(createBody(values));
      const patch = patchBody(values, editor.initial);
      return Object.keys(patch).length > 0 ? api.updateGoal(editing.id, patch) : null;
    },
    onSuccess: () => onSaved(!editing),
    onError: (error) => {
      const found = serverErrors(error, t('errorGeneric'));
      setErrors(found.fields);
      setFormError(found.form);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const missing: Errors = {};
    if (!values.name.trim()) missing.name = t('webGoalsRequiredError');
    if (!values.target_amount.trim()) missing.target_amount = t('webGoalsRequiredError');
    if (values.month && !/^\d{4}-(0[1-9]|1[0-2])$/.test(values.month)) missing.target_date = t('webGoalsMonthError');
    setErrors(missing);
    setFormError(null);
    if (Object.keys(missing).length === 0) save.mutate();
  }

  const set = <K extends keyof Values>(key: K) => (value: Values[K]) => setValues((current) => ({ ...current, [key]: value }));
  const amountField = (key: 'target_amount' | 'current_savings' | 'monthly_contribution', title: string) => (
    <Field label={title} error={errors[key]}>
      {(props) => (
        <Input
          {...props}
          name={key}
          inputMode="decimal"
          autoComplete="off"
          value={values[key]}
          onChange={(event) => set(key)(event.target.value)}
        />
      )}
    </Field>
  );

  return (
    <Dialog
      open
      wide
      onClose={onClose}
      title={editing ? t('webGoalsEditTitle') : t('webGoalsAddTitle')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" form={formId} loading={save.isPending}>
            {t('webGoalsSave')}
          </Button>
        </>
      }
    >
      {editor.prefilled && <p className="mb-4 rounded-card bg-cyan/10 p-3 text-sm text-navy">{t('webGoalsPrefilled')}</p>}
      {formError && (
        <p role="alert" className="mb-4 rounded-card bg-red-soft p-3 text-sm font-medium text-red-ink">
          {formError}
        </p>
      )}
      <form id={formId} noValidate onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <Field label={t('webGoalsFieldName')} hint={t('webGoalsFieldNameHint')} error={errors.name}>
            {(props) => (
              <Input {...props} name="name" maxLength={60} autoComplete="off" value={values.name} onChange={(event) => set('name')(event.target.value)} />
            )}
          </Field>
        </div>
        <Field label={t('webGoalsFieldType')} error={errors.type}>
          {(props) => (
            <Select {...props} name="type" value={values.type} onChange={(event) => set('type')(event.target.value as GoalType)}>
              {GOAL_TYPES.map((type) => (
                <option key={type} value={type}>
                  {typeLabel(type)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t('webGoalsFieldPriority')} error={errors.priority}>
          {(props) => (
            <Select {...props} name="priority" value={values.priority} onChange={(event) => set('priority')(event.target.value as GoalPriority)}>
              {GOAL_PRIORITIES.map((priority) => (
                <option key={priority} value={priority}>
                  {label('webGoalsPriority_', priority)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        {amountField('target_amount', t('webGoalsFieldTarget'))}
        {amountField('current_savings', t('webGoalsFieldSaved'))}
        {amountField('monthly_contribution', t('webGoalsFieldMonthly'))}
        <Field label={t('webGoalsFieldMonth')} hint={t('webGoalsFieldMonthHint')} error={errors.target_date}>
          {(props) => (
            <Input
              {...props}
              type="month"
              name="target_month"
              placeholder="2028-12"
              value={values.month}
              onChange={(event) => set('month')(event.target.value)}
            />
          )}
        </Field>
      </form>
    </Dialog>
  );
}

// The signed-in shell (design system §9, §10: TopBar, CommandPalette, ProfileMenu, ActionMenu, SetupChecklist,
// ProgressDashes).

import { Bell, Check, ChevronDown, LogOut, Search, X, type LucideIcon } from 'lucide-react';
import {
  Fragment,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
} from 'react';

import { Link } from 'react-router';

import { useI18n } from '../i18n/I18nProvider';
import { Avatar, cx, ic, icSm, StatusPill, useFocusTrap, useScrollLock } from './core';

const CHIP =
  'inline-flex h-10 items-center gap-2 rounded-tile border border-mist bg-white px-3 text-sm font-semibold whitespace-nowrap text-ink';

function isMac(): boolean {
  return typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
}

/** Opens the command palette on Ctrl K / ⌘ K, anywhere in the app. */
export function useCommandShortcut(onOpen: () => void): void {
  useEffect(() => {
    const onKey = (event: globalThis.KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        onOpen();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onOpen]);
}

// --- floating menu (shared by ProfileMenu and the chip menus) ---------------------------------------------------

function useOutsideClose(ref: RefObject<HTMLElement | null>, open: boolean, close: () => void) {
  useEffect(() => {
    if (!open) return;
    const onDown = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) close();
    };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [ref, open, close]);
}

function menuKeys(event: KeyboardEvent<HTMLElement>, container: HTMLElement | null, close: () => void) {
  const items = [...(container?.querySelectorAll<HTMLElement>('[role^="menuitem"]') ?? [])];
  const at = items.indexOf(document.activeElement as HTMLElement);
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    const next = event.key === 'ArrowDown' ? (at + 1) % items.length : (at - 1 + items.length) % items.length;
    items[next]?.focus();
  } else if (event.key === 'Home') {
    event.preventDefault();
    items[0]?.focus();
  } else if (event.key === 'End') {
    event.preventDefault();
    items[items.length - 1]?.focus();
  } else if (event.key === 'Escape' || event.key === 'Tab') {
    if (event.key === 'Escape') event.preventDefault();
    close();
  }
}

export interface MenuChoice {
  id: string;
  label: ReactNode;
}

/** A chip that opens a small single-choice menu (the acting-for switcher, the language chip). */
export function ChipMenu({
  label,
  icon,
  value,
  choices,
  onChange,
  menuLabel,
}: {
  label: ReactNode;
  icon?: ReactNode;
  value: string;
  choices: MenuChoice[];
  onChange: (id: string) => void;
  menuLabel: string;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const close = () => {
    setOpen(false);
    trigger.current?.focus();
  };
  useOutsideClose(root, open, () => setOpen(false));

  useEffect(() => {
    if (open) root.current?.querySelector<HTMLElement>('[aria-checked="true"], [role="menuitemradio"]')?.focus();
  }, [open]);

  return (
    <div ref={root} className="relative">
      <button
        ref={trigger}
        type="button"
        className={CHIP}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => setOpen((value) => !value)}
        onKeyDown={(event) => {
          if (event.key === 'ArrowDown') {
            event.preventDefault();
            setOpen(true);
          }
        }}
      >
        {icon}
        {label}
        <ChevronDown size={16} strokeWidth={1.8} aria-hidden />
      </button>
      {open && (
        <div
          id={menuId}
          role="menu"
          aria-label={menuLabel}
          onKeyDown={(event) => menuKeys(event, root.current, close)}
          className="absolute right-0 z-40 mt-2 w-56 rounded-2xl border border-mist bg-white p-2 shadow-float"
        >
          {choices.map((choice) => (
            <button
              key={choice.id}
              type="button"
              role="menuitemradio"
              aria-checked={choice.id === value}
              onClick={() => {
                onChange(choice.id);
                close();
              }}
              className="flex h-[42px] w-full items-center gap-3 rounded-[10px] px-3 text-left text-[14.5px] hover:bg-paper focus:bg-paper focus:outline-none"
            >
              <span className="flex-1">{choice.label}</span>
              {choice.id === value && <Check size={16} strokeWidth={2.2} className="text-cyan-ink" aria-hidden />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// --- TopBar -----------------------------------------------------------------------------------------------------

/**
 * TopBar (§9, §10): 68px on surface with a hairline. Breadcrumb, the "Search or jump to…" trigger (Ctrl K / ⌘ K),
 * then the acting-for switcher, language, notifications and the profile menu, each passed in as a slot.
 */
export function TopBar({
  crumbs,
  onSearch,
  actingFor,
  language,
  unread = 0,
  onBell,
  profile,
}: {
  crumbs: Array<{ label: string; to?: string }>;
  onSearch: () => void;
  actingFor?: ReactNode;
  language?: ReactNode;
  unread?: number;
  onBell?: () => void;
  profile?: ReactNode;
}) {
  const { t } = useI18n();
  return (
    <header className="flex h-[68px] items-center gap-3.5 border-b border-mist bg-surface px-7 max-tabs:px-4">
      <nav aria-label={t('dsBreadcrumb')} className="max-w-[40%] shrink-0 truncate text-sm text-slate">
        {crumbs.map((crumb, i) => (
          <Fragment key={i}>
            {i > 0 && <span className="mx-1.5 text-slate-2">/</span>}
            {i === crumbs.length - 1 ? (
              <b className="text-ink" aria-current="page">
                {crumb.label}
              </b>
            ) : crumb.to ? (
              <Link to={crumb.to} className="hover:text-ink">
                {crumb.label}
              </Link>
            ) : (
              crumb.label
            )}
          </Fragment>
        ))}
      </nav>
      <button
        type="button"
        onClick={onSearch}
        aria-keyshortcuts={isMac() ? 'Meta+K' : 'Control+K'}
        className="ml-6 flex h-10 w-[360px] min-w-0 shrink items-center gap-2.5 rounded-tile border border-mist bg-paper px-3 text-sm whitespace-nowrap text-slate-2 max-tight:w-60 max-tabs:hidden"
      >
        <Search {...icSm} className="shrink-0" />
        <span className="min-w-0 truncate">{t('dsSearchJump')}</span>
        <kbd className="ml-auto rounded-md border border-mist bg-white px-1.5 py-0.5 text-[11.5px] font-semibold text-slate">
          {isMac() ? '⌘ K' : 'Ctrl K'}
        </kbd>
      </button>
      <div className="ml-auto flex items-center gap-2.5">
        <button
          type="button"
          onClick={onSearch}
          aria-label={t('dsSearchJump')}
          className="hidden size-10 place-items-center rounded-tile border border-mist bg-white text-ink max-tabs:grid"
        >
          <Search {...ic} />
        </button>
        {actingFor}
        {language}
        {onBell && <NotificationBell unread={unread} onClick={onBell} />}
        {profile}
      </div>
    </header>
  );
}

/** The bell: a red dot when there is something unread (opens the alerts drawer). */
export function NotificationBell({ unread, onClick }: { unread: number; onClick: () => void }) {
  const { t } = useI18n();
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={unread > 0 ? t('dsNotificationsUnread', { count: unread }) : t('dsNotifications')}
      className="relative grid size-10 place-items-center rounded-tile border border-mist bg-white text-ink"
    >
      <Bell {...ic} />
      {unread > 0 && <span aria-hidden className="absolute top-2 right-[9px] size-2 rounded-full border-2 border-white bg-red" />}
    </button>
  );
}

// --- SideDrawer -------------------------------------------------------------------------------------------------

/**
 * A panel from the right edge (§9: the notifications drawer). Modal: focus stays inside, the page behind doesn't
 * scroll, and Esc, the close button or a click outside closes it.
 */
export function SideDrawer({
  open,
  onClose,
  title,
  footer,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  footer?: ReactNode;
  children: ReactNode;
}) {
  const { t } = useI18n();
  const panel = useRef<HTMLDivElement>(null);
  const titleId = useId();
  useFocusTrap(panel, open);
  useScrollLock(open);
  useEffect(() => {
    if (!open) return;
    const onKey = (event: globalThis.KeyboardEvent) => event.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[65] bg-night/45" onMouseDown={onClose}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onMouseDown={(event) => event.stopPropagation()}
        className="absolute inset-y-0 right-0 flex w-[400px] max-w-full flex-col bg-surface text-ink shadow-float motion-safe:animate-drawer-in"
      >
        <div className="flex h-[68px] shrink-0 items-center justify-between border-b border-mist px-5">
          <h2 id={titleId} className="font-display text-[22px] font-bold wdth-86">
            {title}
          </h2>
          <button
            type="button"
            data-autofocus
            onClick={onClose}
            aria-label={t('close')}
            className="grid size-10 place-items-center rounded-tile hover:bg-paper"
          >
            <X {...ic} />
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-3">{children}</div>
        {footer && <div className="shrink-0 border-t border-mist p-4">{footer}</div>}
      </div>
    </div>
  );
}

// --- CommandPalette ---------------------------------------------------------------------------------------------

const GROUPS = ['pages', 'cases', 'actions'] as const;

export interface CommandItem {
  id: string;
  group: (typeof GROUPS)[number];
  label: string;
  hint?: string;
  icon?: LucideIcon;
  onSelect: () => void;
}

/**
 * CommandPalette (§9, §10): modal search over Pages, Cases and Actions. Type to filter, arrow keys to move, Enter to
 * run, Esc to close. Focus stays inside while open.
 */
export function CommandPalette({ open, onClose, items }: { open: boolean; onClose: () => void; items: CommandItem[] }) {
  const { t } = useI18n();
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const dialog = useRef<HTMLDivElement>(null);
  const listId = useId();
  useFocusTrap(dialog, open);

  const groups = GROUPS;
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    const matches = items.filter((item) => !q || `${item.label} ${item.hint ?? ''}`.toLowerCase().includes(q));
    return GROUPS.flatMap((group) => matches.filter((item) => item.group === group));
  }, [items, query]);

  useEffect(() => {
    if (open) {
      setQuery('');
      setActive(0);
    }
  }, [open]);
  useEffect(() => setActive(0), [query]);

  if (!open) return null;

  function run(item: CommandItem | undefined) {
    if (!item) return;
    onClose();
    item.onSelect();
  }

  function onKey(event: KeyboardEvent) {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setActive((index) => (shown.length ? (index + 1) % shown.length : 0));
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActive((index) => (shown.length ? (index - 1 + shown.length) % shown.length : 0));
    } else if (event.key === 'Enter') {
      event.preventDefault();
      run(shown[active]);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      onClose();
    }
  }

  const titles: Record<CommandItem['group'], string> = {
    pages: t('dsPalettePages'),
    cases: t('dsPaletteCases'),
    actions: t('dsPaletteActions'),
  };
  let index = -1;
  return (
    <div className="fixed inset-0 z-[70] grid items-start justify-items-center bg-night/45 px-4 pt-[12vh]" onMouseDown={onClose}>
      <div
        ref={dialog}
        role="dialog"
        aria-modal="true"
        aria-label={t('dsSearchJump')}
        onMouseDown={(event) => event.stopPropagation()}
        onKeyDown={onKey}
        className="w-full max-w-[560px] overflow-hidden rounded-2xl border border-mist bg-white text-ink shadow-float"
      >
        <div className="flex items-center gap-3 border-b border-mist px-4">
          <Search {...ic} className="text-slate-2" />
          <input
            role="combobox"
            aria-expanded="true"
            aria-controls={listId}
            aria-activedescendant={shown[active] ? `${listId}-${shown[active].id}` : undefined}
            aria-autocomplete="list"
            placeholder={t('dsSearchJump')}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            className="h-14 flex-1 bg-transparent text-base outline-none focus-visible:outline-none"
          />
        </div>
        <div id={listId} role="listbox" className="max-h-[50vh] overflow-y-auto p-2">
          {shown.length === 0 && <p className="px-3 py-6 text-center text-sm text-slate">{t('dsPaletteEmpty', { query })}</p>}
          {groups.map((group) => {
            const inGroup = shown.filter((item) => item.group === group);
            if (inGroup.length === 0) return null;
            return (
              <div key={group} role="group" aria-label={titles[group]}>
                <div className="px-3 pt-2 pb-1 text-xs font-semibold text-slate-2">{titles[group]}</div>
                {inGroup.map((item) => {
                  index += 1;
                  const mine = index;
                  const Icon = item.icon;
                  return (
                    <div
                      key={item.id}
                      id={`${listId}-${item.id}`}
                      role="option"
                      aria-selected={mine === active}
                      onMouseEnter={() => setActive(mine)}
                      onClick={() => run(item)}
                      className={cx(
                        'flex h-11 cursor-pointer items-center gap-3 rounded-[10px] px-3 text-[14.5px]',
                        mine === active && 'bg-paper',
                      )}
                    >
                      {Icon && <Icon {...icSm} className="text-slate" />}
                      <span className="flex-1 truncate">{item.label}</span>
                      {item.hint && <span className="text-xs text-slate-2">{item.hint}</span>}
                    </div>
                  );
                })}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

// --- ProfileMenu ------------------------------------------------------------------------------------------------

export interface ProfileItem {
  label: string;
  icon: LucideIcon;
  onSelect: () => void;
}

const MENU_PLACEMENT = {
  below: 'right-0 mt-2.5 w-[280px]',
  above: 'bottom-full left-0 mb-2 w-full min-w-[232px]',
  right: 'bottom-0 left-full ml-5 w-[260px]',
} as const;

/**
 * ProfileMenu (§9, §10): the avatar opens a floating menu (radius 16, shadow) with the name and masked phone, the
 * account items, and Log out in red, separated. The sidebar's user card reuses it with its own trigger and placement.
 */
export function ProfileMenu({
  user,
  items,
  onLogout,
  label,
  triggerContent,
  triggerClassName = 'rounded-full outline-3 outline-cyan-wash',
  placement = 'below',
  showHeader = true,
}: {
  user: { name: string; phone: string };
  items: ProfileItem[];
  onLogout: () => void;
  label?: string;
  triggerContent?: ReactNode;
  triggerClassName?: string;
  placement?: keyof typeof MENU_PLACEMENT;
  showHeader?: boolean;
}) {
  const { t } = useI18n();
  const menuLabel = label ?? t('dsProfileMenu');
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const close = () => {
    setOpen(false);
    trigger.current?.focus();
  };
  useOutsideClose(root, open, () => setOpen(false));
  useEffect(() => {
    if (open) root.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
  }, [open]);

  const item = (label: string, Icon: LucideIcon, onSelect: () => void, danger = false) => (
    <button
      key={label}
      type="button"
      role="menuitem"
      onClick={() => {
        setOpen(false);
        onSelect();
      }}
      className={cx(
        'flex h-[42px] w-full items-center gap-3 rounded-[10px] px-3 text-left text-[14.5px] hover:bg-paper focus:bg-paper focus:outline-none',
        danger && 'text-red-ink',
      )}
    >
      <Icon {...ic} />
      {label}
    </button>
  );

  return (
    <div ref={root} className="relative">
      <button
        ref={trigger}
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        aria-label={menuLabel}
        onClick={() => setOpen((value) => !value)}
        onKeyDown={(event) => {
          if (event.key === 'ArrowDown' || (placement !== 'below' && event.key === 'ArrowUp')) {
            event.preventDefault();
            setOpen(true);
          }
        }}
        className={triggerClassName}
      >
        {triggerContent ?? <Avatar name={user.name} tone="cyan" />}
      </button>
      {open && (
        <div
          id={menuId}
          role="menu"
          aria-label={menuLabel}
          onKeyDown={(event) => menuKeys(event, root.current, close)}
          className={cx(
            'absolute z-40 rounded-2xl border border-mist bg-white p-2 text-ink shadow-float',
            MENU_PLACEMENT[placement],
          )}
        >
          {showHeader && (
            <div className="mb-1.5 flex items-center gap-3 border-b border-mist p-3">
              <Avatar name={user.name} size={36} tone="cyan" />
              <div className="min-w-0">
                <b className="block truncate text-[14.5px]">{user.name}</b>
                <div className="tabular text-[12.5px] font-medium text-slate">{user.phone}</div>
              </div>
            </div>
          )}
          {items.map((entry) => item(entry.label, entry.icon, entry.onSelect))}
          <div className="mt-1.5 border-t border-mist pt-1.5">{item(t('dsLogOut'), LogOut, onLogout, true)}</div>
        </div>
      )}
    </div>
  );
}

// --- ActionMenu -------------------------------------------------------------------------------------------------

export interface ActionItem {
  label: string;
  icon: LucideIcon;
  onSelect: () => void;
  danger?: boolean;
}

/** A "more" button that opens a small menu of actions for one item (a goal card). */
export function ActionMenu({ label, icon: Icon, items }: { label: string; icon: LucideIcon; items: ActionItem[] }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const close = () => {
    setOpen(false);
    trigger.current?.focus();
  };
  useOutsideClose(root, open, () => setOpen(false));
  useEffect(() => {
    if (open) root.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
  }, [open]);

  return (
    <div ref={root} className="relative">
      <button
        ref={trigger}
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        aria-label={label}
        title={label}
        onClick={() => setOpen((value) => !value)}
        onKeyDown={(event) => {
          if (event.key === 'ArrowDown') {
            event.preventDefault();
            setOpen(true);
          }
        }}
        className="grid size-11 place-items-center rounded-tile text-slate hover:bg-paper hover:text-ink"
      >
        <Icon {...ic} />
      </button>
      {open && (
        <div
          id={menuId}
          role="menu"
          aria-label={label}
          onKeyDown={(event) => menuKeys(event, root.current, close)}
          className="absolute right-0 z-40 mt-1 w-56 rounded-2xl border border-mist bg-white p-2 text-ink shadow-float"
        >
          {items.map((entry) => (
            <button
              key={entry.label}
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                entry.onSelect();
              }}
              className={cx(
                'flex h-[42px] w-full items-center gap-3 rounded-[10px] px-3 text-left text-[14.5px] hover:bg-paper focus:bg-paper focus:outline-none',
                entry.danger && 'text-red-ink',
              )}
            >
              <entry.icon {...ic} />
              {entry.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// --- SetupChecklist ---------------------------------------------------------------------------------------------

export interface SetupTask {
  id: string;
  title: ReactNode;
  body: ReactNode;
  done: boolean;
  /** An inline button; it never wraps. */
  action?: ReactNode;
}

/** SetupChecklist (§9, §10): progress bar plus tasks with status beads (green check when done) and inline buttons. */
export function SetupChecklist({ title, tasks }: { title: ReactNode; tasks: SetupTask[] }) {
  const { t } = useI18n();
  const done = tasks.filter((task) => task.done).length;
  return (
    <section className="rounded-panel border border-mist bg-surface p-[22px]">
      <div className="flex items-center gap-3">
        <b className="text-[17px]">{title}</b>
        <StatusPill tone="cyan" className="ml-auto">
          {t('dsSetupProgress', { done, total: tasks.length })}
        </StatusPill>
      </div>
      <div
        className="mt-3.5 mb-1.5 h-2 overflow-hidden rounded-[4px] bg-[#eef2f7]"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={tasks.length}
        aria-valuenow={done}
        aria-label={t('dsSetupProgress', { done, total: tasks.length })}
      >
        <div className="h-full rounded-[4px] bg-green transition-[width] duration-500" style={{ width: `${(done / Math.max(1, tasks.length)) * 100}%` }} />
      </div>
      <ol>
        {tasks.map((task, i) => (
          <li key={task.id} className="flex items-center gap-4 border-t border-mist py-[18px] first:border-t-0 max-narrow:flex-wrap">
            <span
              className={cx(
                'grid size-9 shrink-0 place-items-center rounded-full font-bold',
                task.done ? 'bg-green text-white' : 'bg-cyan-wash text-cyan-ink',
              )}
              aria-hidden
            >
              {task.done ? <Check size={18} strokeWidth={2.6} /> : i + 1}
            </span>
            <div className="min-w-0 flex-1 max-narrow:basis-[calc(100%-52px)]">
              <b className="text-base">
                {task.title}
                {task.done && <span className="sr-only"> ({t('dsDone')})</span>}
              </b>
              <p className="mt-[3px] text-sm text-slate">{task.body}</p>
            </div>
            {task.action && <div className="shrink-0 whitespace-nowrap max-narrow:pl-[52px]">{task.action}</div>}
          </li>
        ))}
      </ol>
    </section>
  );
}

// --- ProgressDashes ---------------------------------------------------------------------------------------------

/** ProgressDashes (§10): onboarding steps. Ink on day, cyan on night. */
export function ProgressDashes({ total, current, tone = 'day' }: { total: number; current: number; tone?: 'day' | 'night' }) {
  const { t } = useI18n();
  return (
    <div
      className="flex gap-1.5"
      role="progressbar"
      aria-valuemin={1}
      aria-valuemax={total}
      aria-valuenow={current}
      aria-label={t('dsStepOf', { current, total })}
    >
      {Array.from({ length: total }, (_, i) => (
        <i
          key={i}
          className={cx(
            'block h-1 w-[22px] rounded-sm',
            i < current ? (tone === 'night' ? 'bg-cyan' : 'bg-ink') : tone === 'night' ? 'bg-[#22396a]' : 'bg-mist',
          )}
        />
      ))}
    </div>
  );
}

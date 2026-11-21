// App navigation (design system §9, §10: TabBar, Sidebar).

import { ChevronDown, ChevronsUpDown, Ellipsis, Mic, X, type LucideIcon } from 'lucide-react';
import { useEffect, useId, useRef, useState, type FocusEvent, type MouseEvent, type ReactNode } from 'react';
import { Link, matchPath, NavLink, useLocation } from 'react-router';

import { useI18n } from '../i18n/I18nProvider';
import { Avatar, cx, DsLogo, ic, useFocusTrap, useScrollLock } from './core';
import { ProfileMenu, type ProfileItem } from './shell';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  count?: number;
  end?: boolean;
}

/** A labelled group of sidebar items. `id` keys its open/closed state in localStorage. */
export interface NavSection {
  id: string;
  label: string;
  items: NavItem[];
  /** Open until the visitor closes it (otherwise it starts closed). */
  defaultOpen?: boolean;
}

const NAV_ICON = { size: 18, strokeWidth: 1.75, 'aria-hidden': true } as const;
const SECTIONS_KEY = 'saathi.nav.sections';

function isAt(item: NavItem, pathname: string): boolean {
  return matchPath({ path: item.to, end: !!item.end }, pathname) !== null;
}

/**
 * TabBar (§10): Home, Alerts, Family and More. The current tab is ink, the rest slate-2; a red count marks unread.
 * With `sos`, a floating red Money SOS button sits in the middle (web ≤768px, §9). With `more`, the last tab opens a
 * sheet with the sidebar's other sections, so every page stays one tap away.
 */
export function TabBar({
  items,
  sos,
  label,
  more,
}: {
  items: NavItem[];
  sos?: { to: string; label: string };
  label: string;
  more?: { label: string; sections: NavSection[] };
}) {
  const [sheet, setSheet] = useState(false);
  const { pathname } = useLocation();
  const all: Array<NavItem | 'more'> = more ? [...items, 'more'] : items;
  const half = Math.ceil(all.length / 2);
  const cells: Array<NavItem | 'more' | 'sos'> = sos ? [...all.slice(0, half), 'sos', ...all.slice(half)] : all;
  const inMore = !!more && more.sections.some((section) => section.items.some((item) => isAt(item, pathname)));
  const tab = (active: boolean) =>
    cx('relative flex flex-col items-center gap-1 text-[11.5px] font-semibold', active ? 'text-ink' : 'text-slate-2');
  return (
    <>
      <nav
        aria-label={label}
        className="grid h-[84px] border-t border-mist bg-white/92 px-2 pt-2.5 pb-[22px] backdrop-blur-md"
        style={{ gridTemplateColumns: `repeat(${cells.length}, minmax(0, 1fr))` }}
      >
        {cells.map((cell) =>
          cell === 'sos' ? (
            <Link key="sos" to={sos!.to} aria-label={sos!.label} className="flex justify-center">
              <span className="-mt-6 grid size-14 place-items-center rounded-full bg-red text-white shadow-[0_8px_24px_rgb(229_72_77/0.45)] ring-4 ring-white">
                <Mic {...ic} size={24} />
              </span>
            </Link>
          ) : cell === 'more' ? (
            <button key="more" type="button" aria-haspopup="dialog" onClick={() => setSheet(true)} className={tab(inMore)}>
              <Ellipsis {...ic} />
              {more!.label}
            </button>
          ) : (
            <NavLink key={cell.to} to={cell.to} end={cell.end} className={({ isActive }) => tab(isActive)}>
              <cell.icon {...ic} />
              {cell.label}
              {cell.count ? (
                <span className="tabular absolute -top-0.5 right-[30%] grid h-4 min-w-4 place-items-center rounded-lg bg-red px-1 text-[10px] text-white">
                  {cell.count}
                </span>
              ) : null}
            </NavLink>
          ),
        )}
      </nav>
      {more && <MoreSheet open={sheet} onClose={() => setSheet(false)} title={more.label} sections={more.sections} />}
    </>
  );
}

/** The tab bar's "More": a bottom sheet with the remaining pages, grouped like the sidebar. */
function MoreSheet({ open, onClose, title, sections }: { open: boolean; onClose: () => void; title: string; sections: NavSection[] }) {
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
        className="absolute inset-x-0 bottom-0 max-h-[85dvh] overflow-y-auto rounded-t-sheet bg-surface px-4 pt-3 pb-[calc(20px+env(safe-area-inset-bottom))] text-ink shadow-float motion-safe:animate-rise"
      >
        <div className="mx-auto mb-2 h-1 w-10 rounded-full bg-mist" aria-hidden />
        <div className="flex items-center justify-between pb-1">
          <h2 id={titleId} className="font-display text-xl font-bold wdth-86">
            {title}
          </h2>
          <button type="button" data-autofocus onClick={onClose} aria-label={t('close')} className="grid size-11 place-items-center rounded-tile hover:bg-paper">
            <X {...ic} />
          </button>
        </div>
        {sections.map((section) => (
          <div key={section.id} role="group" aria-label={section.label || undefined} className="pt-3">
            {section.label && <div className="px-1 pb-2 text-xs font-semibold text-slate">{section.label}</div>}
            <div className="grid grid-cols-2 gap-2">
              {section.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={onClose}
                  className={({ isActive }) =>
                    cx(
                      'flex min-h-12 items-center gap-2.5 rounded-tile border px-3 text-sm font-medium',
                      isActive ? 'border-cyan/40 bg-cyan-wash text-ink' : 'border-mist bg-paper text-ink',
                    )
                  }
                >
                  <item.icon {...NAV_ICON} className="shrink-0 text-slate" />
                  <span className="min-w-0 leading-tight">{item.label}</span>
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function readSections(): Record<string, boolean> {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(SECTIONS_KEY) ?? '{}');
    return saved && typeof saved === 'object' ? (saved as Record<string, boolean>) : {};
  } catch {
    return {};
  }
}

/** Which sections are open: remembered per visitor, and the one holding the current page always opens. */
function useOpenSections(sections: NavSection[]) {
  const { pathname } = useLocation();
  const current = sections.find((section) => section.items.some((item) => isAt(item, pathname)))?.id;
  const [open, setOpen] = useState<Record<string, boolean>>(() => {
    const state = { ...Object.fromEntries(sections.map((section) => [section.id, !!section.defaultOpen])), ...readSections() };
    return current ? { ...state, [current]: true } : state;
  });
  const save = (next: Record<string, boolean>) => {
    try {
      localStorage.setItem(SECTIONS_KEY, JSON.stringify(next));
    } catch {
      // Private mode: the choice lasts for this visit only.
    }
    return next;
  };
  useEffect(() => {
    if (current) setOpen((state) => (state[current] ? state : save({ ...state, [current]: true })));
  }, [current]);
  const toggle = (id: string) => setOpen((state) => save({ ...state, [id]: !state[id] }));
  return { open, toggle };
}

/** The icon rail's labels: one floating tooltip beside the hovered or focused icon (the rail's scroll area would clip a nested one). */
function useRailTip() {
  const [tip, setTip] = useState<{ label: string; top: number; left: number } | null>(null);
  const show = (label: string) => (event: MouseEvent<HTMLElement> | FocusEvent<HTMLElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    setTip({ label, top: box.top + box.height / 2, left: box.right + 12 });
  };
  const hide = () => setTip(null);
  const props = (label: string) => ({ onMouseEnter: show(label), onFocus: show(label), onMouseLeave: hide, onBlur: hide });
  const node = tip && (
    <div
      role="tooltip"
      className="pointer-events-none fixed z-[60] -translate-y-1/2 rounded-lg bg-ink px-2.5 py-1.5 text-[13px] font-medium whitespace-nowrap text-white shadow-float ring-1 ring-white/10"
      style={{ top: tip.top, left: tip.left }}
    >
      {tip.label}
    </div>
  );
  return { props, hide, node };
}

const ROW_FOCUS = 'focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:rounded-[10px]';

/**
 * Sidebar (§9, §10): night, 248px. Logo, the Money SOS button (always one click away), the primary items, then
 * collapsible labelled sections (open state remembered; the current page's section opens itself) and the user card,
 * which opens the account menu (settings, consents, language, help, log out). `collapsed` is the 72px icon rail
 * (≤1200px): every item as an icon with a tooltip, sections separated by hairlines.
 */
export function Sidebar({
  items,
  sections = [],
  sos,
  user,
  menu,
  collapsed = false,
  label,
}: {
  items: NavItem[];
  sections?: NavSection[];
  sos: { to: string; label: string };
  user: { name: string; detail?: ReactNode; phone?: string };
  menu?: { label: string; items: ProfileItem[]; onLogout: () => void };
  collapsed?: boolean;
  label: string;
}) {
  const uid = useId();
  const { open, toggle } = useOpenSections(sections);
  const tip = useRailTip();

  const link = (item: NavItem) => (
    <NavLink
      key={item.to}
      to={item.to}
      end={item.end}
      aria-label={collapsed ? (item.count ? `${item.label} (${item.count})` : item.label) : undefined}
      {...(collapsed ? tip.props(item.label) : {})}
      className={({ isActive }) =>
        cx(
          'group relative flex shrink-0 items-center rounded-[10px] transition-colors duration-150',
          ROW_FOCUS,
          collapsed ? 'mx-auto size-10 justify-center' : 'h-9 gap-3 pr-2 pl-2.5 text-sm font-medium',
          isActive ? 'bg-cyan/[0.13] text-white' : 'text-on-night-body hover:bg-white/[0.05] hover:text-white',
        )
      }
    >
      {({ isActive }) => (
        <>
          {isActive && !collapsed && <span aria-hidden className="absolute inset-y-2 left-0 w-[3px] rounded-full bg-cyan" />}
          <span className="relative grid place-items-center">
            <item.icon {...NAV_ICON} className={cx('transition-colors', isActive ? 'text-cyan' : 'text-on-night-faint group-hover:text-on-night')} />
            {collapsed && item.count ? <span className="absolute -top-1 -right-1.5 size-2 rounded-full bg-red ring-2 ring-night" aria-hidden /> : null}
          </span>
          {!collapsed && <span className="min-w-0 flex-1 truncate">{item.label}</span>}
          {!collapsed && item.count ? (
            <span className="tabular grid h-5 min-w-5 place-items-center rounded-full bg-white/[0.09] px-1.5 text-[11px] font-semibold text-on-night">
              {item.count}
            </span>
          ) : null}
        </>
      )}
    </NavLink>
  );

  const section = (group: NavSection) => {
    if (collapsed) {
      return (
        <div key={group.id} role="group" aria-label={group.label} className="flex flex-col gap-1">
          <div aria-hidden className="mx-auto my-2 h-px w-6 bg-white/[0.09]" />
          {group.items.map(link)}
        </div>
      );
    }
    const isOpen = !!open[group.id];
    const listId = `${uid}-${group.id}`;
    return (
      <div key={group.id} role="group" aria-label={group.label} className="mt-5 flex flex-col">
        <button
          type="button"
          aria-expanded={isOpen}
          aria-controls={listId}
          onClick={() => toggle(group.id)}
          className={cx(
            'group flex h-7 shrink-0 items-center gap-2 rounded-lg px-2.5 text-left text-[11px] font-semibold tracking-[0.08em] text-on-night-faint uppercase transition-colors hover:text-on-night',
            '[&:lang(hi)]:text-xs [&:lang(hi)]:tracking-normal [&:lang(mr)]:text-xs [&:lang(mr)]:tracking-normal',
            ROW_FOCUS,
          )}
        >
          <span className="min-w-0 flex-1 truncate">{group.label}</span>
          <ChevronDown
            size={14}
            strokeWidth={2}
            aria-hidden
            className={cx('shrink-0 opacity-70 transition-transform duration-200 group-hover:opacity-100', !isOpen && '-rotate-90')}
          />
        </button>
        <div
          id={listId}
          inert={!isOpen}
          aria-hidden={!isOpen || undefined}
          className={cx('grid transition-[grid-template-rows,opacity] duration-200 ease-sheet', isOpen ? 'grid-rows-[1fr]' : 'grid-rows-[0fr] opacity-0')}
        >
          <div className="min-h-0 overflow-hidden">
            <div className="flex flex-col gap-0.5 pt-1">{group.items.map(link)}</div>
          </div>
        </div>
      </div>
    );
  };

  const card = (
    <>
      <Avatar name={user.name} size={collapsed ? 34 : 32} tone="cyan" />
      {!collapsed && (
        <>
          <span className="min-w-0 flex-1 text-left">
            <span className="block truncate text-sm font-semibold text-white">{user.name}</span>
            {user.detail && <span className="block truncate text-xs text-on-night-muted">{user.detail}</span>}
          </span>
          {menu && <ChevronsUpDown size={16} strokeWidth={1.75} aria-hidden className="shrink-0 text-on-night-faint" />}
        </>
      )}
    </>
  );

  return (
    <aside className={cx('flex h-full flex-col bg-night text-on-night-body', collapsed ? 'w-[72px]' : 'w-[248px]')}>
      <div className={cx('shrink-0 text-white', collapsed ? 'flex justify-center pt-5 pb-4' : 'px-5 pt-6 pb-5')}>
        <DsLogo compact={collapsed} tone="onDark" />
      </div>
      <div className={cx('shrink-0', collapsed ? 'flex justify-center pb-2' : 'px-3 pb-3')}>
        {collapsed ? (
          <Link
            to={sos.to}
            aria-label={sos.label}
            {...tip.props(sos.label)}
            className="grid size-10 place-items-center rounded-xl bg-red text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.18),0_8px_20px_-10px_rgb(229_72_77/0.75)] transition-colors hover:bg-red-ink focus-visible:rounded-xl"
          >
            <Mic size={18} strokeWidth={2} aria-hidden />
          </Link>
        ) : (
          <Link
            to={sos.to}
            className="group flex h-10 w-full items-center gap-2.5 rounded-xl bg-white/[0.06] pr-3 pl-1.5 text-sm font-semibold text-white ring-1 ring-white/[0.08] transition-colors ring-inset hover:bg-white/[0.09] hover:ring-red/40 focus-visible:rounded-xl"
          >
            <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-red shadow-[inset_0_1px_0_rgb(255_255_255/0.2),0_4px_12px_-4px_rgb(229_72_77/0.8)]">
              <Mic size={15} strokeWidth={2.2} aria-hidden />
            </span>
            <span className="min-w-0 flex-1 truncate">{sos.label}</span>
          </Link>
        )}
      </div>
      <nav
        aria-label={label}
        onScroll={tip.hide}
        className={cx(
          // The bottom fade hints at more items below; the extra bottom padding lets the last one scroll clear of it.
          'flex min-h-0 flex-1 flex-col overflow-y-auto overscroll-contain pt-2 pb-6 [mask-image:linear-gradient(to_bottom,black_calc(100%-28px),transparent)]',
          collapsed ? 'scrollbar-none gap-1 px-2' : 'scrollbar-night px-3',
        )}
      >
        <div className={cx('flex flex-col', collapsed ? 'gap-1' : 'gap-0.5')}>{items.map(link)}</div>
        {sections.map(section)}
      </nav>
      <div className={cx('shrink-0 border-t border-white/[0.07]', collapsed ? 'flex justify-center px-2 py-3' : 'p-3')}>
        {menu ? (
          <div
            {...(collapsed ? { onMouseEnter: tip.props(menu.label).onMouseEnter, onMouseLeave: tip.hide, onClickCapture: tip.hide } : {})}
            className={collapsed ? undefined : 'w-full'}
          >
            <ProfileMenu
              user={{ name: user.name, phone: user.phone ?? '' }}
              items={menu.items}
              onLogout={menu.onLogout}
              label={menu.label}
              placement={collapsed ? 'right' : 'above'}
              showHeader={collapsed}
              triggerContent={card}
              triggerClassName={cx(
                'flex items-center rounded-xl transition-colors hover:bg-white/[0.05] focus-visible:rounded-xl aria-expanded:bg-white/[0.07]',
                collapsed ? 'size-11 justify-center' : 'w-full gap-3 px-2 py-2',
              )}
            />
          </div>
        ) : (
          <div className={cx('flex items-center gap-3', !collapsed && 'px-2 py-2')}>{card}</div>
        )}
      </div>
      {tip.node}
    </aside>
  );
}

// App navigation (design system §9, §10: TabBar, Sidebar).

import { Mic, type LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';
import { NavLink } from 'react-router';

import { Avatar, cx, DsLogo, ic } from './core';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  count?: number;
  end?: boolean;
}

/**
 * TabBar (§10): four tabs (Home, Alerts, Family, Money back). The current tab is ink, the rest slate-2; a red count
 * marks unread. With `sos`, a floating red Money SOS button sits in the middle (web ≤768px, §9).
 */
export function TabBar({ items, sos, label }: { items: NavItem[]; sos?: { to: string; label: string }; label: string }) {
  const half = Math.ceil(items.length / 2);
  const cells: Array<NavItem | 'sos'> = sos ? [...items.slice(0, half), 'sos', ...items.slice(half)] : items;
  return (
    <nav
      aria-label={label}
      className="grid h-[84px] border-t border-mist bg-white/92 px-2 pt-2.5 pb-[22px] backdrop-blur-md"
      style={{ gridTemplateColumns: `repeat(${cells.length}, minmax(0, 1fr))` }}
    >
      {cells.map((cell) =>
        cell === 'sos' ? (
          <NavLink key="sos" to={sos!.to} aria-label={sos!.label} className="flex justify-center">
            <span className="-mt-6 grid size-14 place-items-center rounded-full bg-red text-white shadow-[0_8px_24px_rgb(229_72_77/0.45)] ring-4 ring-white">
              <Mic {...ic} size={24} />
            </span>
          </NavLink>
        ) : (
          <NavLink
            key={cell.to}
            to={cell.to}
            end={cell.end}
            className={({ isActive }) =>
              cx('relative flex flex-col items-center gap-1 text-[11.5px] font-semibold', isActive ? 'text-ink' : 'text-slate-2')
            }
          >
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
  );
}

/**
 * Sidebar (§9, §10): night, 248px. Logo, the red Money SOS button (always one click away), the main items, optional
 * labelled sections, an "Account" group and the user block. `collapsed` is the 72px icon rail (≤1200px) with tooltips.
 */
export function Sidebar({
  items,
  sections,
  groupLabel,
  groupItems,
  sos,
  user,
  collapsed = false,
  label,
}: {
  items: NavItem[];
  sections?: Array<{ label: string; items: NavItem[] }>;
  groupLabel?: string;
  groupItems?: NavItem[];
  sos: { to: string; label: string };
  user: { name: string; detail?: ReactNode; action?: ReactNode };
  collapsed?: boolean;
  label: string;
}) {
  const link = (item: NavItem) => (
    <NavLink
      key={item.to}
      to={item.to}
      end={item.end}
      title={collapsed ? item.label : undefined}
      aria-label={collapsed ? item.label : undefined}
      className={({ isActive }) =>
        cx(
          'flex h-[42px] items-center gap-3 rounded-tile text-[14.5px] font-[550] transition-colors',
          collapsed ? 'justify-center' : 'px-3',
          isActive ? 'bg-night-2 text-white' : 'text-[#c9d6ea] hover:bg-night-2/60 hover:text-white',
        )
      }
    >
      <span className="relative">
        <item.icon {...ic} />
        {collapsed && item.count ? <span className="absolute -top-1 -right-1 size-2 rounded-full bg-red" aria-hidden /> : null}
      </span>
      {!collapsed && <span className="flex-1">{item.label}</span>}
      {!collapsed && item.count ? (
        <span className="tabular rounded-[9px] bg-red px-[7px] py-px text-[11px] font-bold text-white">{item.count}</span>
      ) : null}
    </NavLink>
  );

  return (
    <aside
      className={cx('flex h-full flex-col gap-1 bg-night py-6 text-[#c9d6ea]', collapsed ? 'w-[72px] px-3' : 'w-[248px] px-[18px]')}
    >
      <div className={cx('pb-[22px] text-white', collapsed ? 'flex justify-center' : 'px-2')}>
        <DsLogo compact={collapsed} tone="onDark" />
      </div>
      <NavLink
        to={sos.to}
        title={collapsed ? sos.label : undefined}
        aria-label={collapsed ? sos.label : undefined}
        className={cx(
          'mb-[18px] flex h-[46px] items-center justify-center gap-2 rounded-tile bg-red text-[14.5px] font-[650] text-white hover:bg-red-ink',
        )}
      >
        <Mic size={18} strokeWidth={1.8} aria-hidden />
        {!collapsed && sos.label}
      </NavLink>
      <nav aria-label={label} className="flex min-h-0 flex-col gap-1 overflow-y-auto">
        {items.map(link)}
        {sections?.map((section) => (
          <div key={section.label} role="group" aria-label={section.label} className="flex flex-col gap-1">
            {collapsed ? (
              <div className="my-2 border-t border-[#1b2f58]" />
            ) : (
              <div className="px-3 pt-4 pb-1.5 text-xs font-semibold text-[#6f86ad]">{section.label}</div>
            )}
            {section.items.map(link)}
          </div>
        ))}
        {groupItems && groupItems.length > 0 && (
          <>
            {groupLabel && !collapsed && <div className="px-3 pt-4 pb-1.5 text-xs font-semibold text-[#6f86ad]">{groupLabel}</div>}
            {collapsed && <div className="my-2 border-t border-[#1b2f58]" />}
            {groupItems.map(link)}
          </>
        )}
      </nav>
      <div className={cx('mt-auto flex items-center gap-2.5 border-t border-[#1b2f58] pt-3.5', collapsed ? 'justify-center' : 'px-2')}>
        <Avatar name={user.name} size={36} tone="cyan" />
        {!collapsed && (
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-semibold text-white">{user.name}</div>
            {user.detail && <div className="truncate text-xs text-[#8ea3c6]">{user.detail}</div>}
          </div>
        )}
        {!collapsed && user.action}
      </div>
    </aside>
  );
}

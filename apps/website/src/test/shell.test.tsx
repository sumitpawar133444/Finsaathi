import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { config } from '../lib/config';
import { fakeApi, renderAt, SIGNED_IN } from './harness';

const NEW_USER = {
  ...SIGNED_IN,
  'GET /aa/consents': [],
  'GET /family': { my_circle: null, member_of: [] },
  'GET /cashflow': { horizon_days: 14, accounts: [] },
};

describe('app shell', () => {
  it('has the §9 sidebar: Money SOS, the primary pages, then Money open and the other sections closed', async () => {
    fakeApi(SIGNED_IN);
    renderAt('/app');
    const [sidebar] = await screen.findAllByRole('navigation', { name: 'Main' });
    // "Alerts10": the unread count sits in the link.
    await waitFor(() =>
      expect(within(sidebar).getAllByRole('link').map((link) => link.textContent)).toEqual([
        'Home',
        'Ask Saathi',
        'Alerts10',
        'Cases',
        'Family',
        'Insights',
        'Transactions',
        'Subscriptions',
        'Statements',
      ]),
    );
    expect(within(sidebar).getByRole('link', { name: 'Ask Saathi' })).toHaveAttribute('href', '/app/assistant');
    expect(within(sidebar).getAllByRole('group').map((group) => group.getAttribute('aria-label'))).toEqual(['Money', 'Planning', 'Borrow & recover']);
    expect(within(sidebar).getByRole('button', { name: 'Money' })).toHaveAttribute('aria-expanded', 'true');
    expect(within(sidebar).getByRole('button', { name: 'Planning' })).toHaveAttribute('aria-expanded', 'false');
    expect(within(sidebar).getByRole('button', { name: 'Borrow & recover' })).toHaveAttribute('aria-expanded', 'false');
    const hrefs = (name: string) =>
      within(within(sidebar).getByRole('group', { name })).getAllByRole('link', { hidden: true }).map((link) => link.getAttribute('href'));
    expect(hrefs('Money')).toEqual(['/app/insights', '/app/transactions', '/app/subscriptions', '/app/statements']);
    expect(hrefs('Planning')).toEqual(['/app/goals', '/app/budget', '/app/plan', '/app/profile-money', '/app/reviews']);
    expect(hrefs('Borrow & recover')).toEqual(['/app/loans', '/app/recover']);
    // Account pages moved to the user card's menu.
    expect(within(sidebar).queryByRole('link', { name: 'Settings', hidden: true })).not.toBeInTheDocument();
    // The full sidebar, the icon rail and the tab bar's floating button.
    const sos = screen.getAllByRole('link', { name: 'Money SOS' });
    expect(sos).toHaveLength(3);
    for (const link of sos) expect(link).toHaveAttribute('href', '/app/assistant');
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Home');
  });

  it('sidebar sections open and close, and the choice is remembered', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    const { unmount } = renderAt('/app');
    const [sidebar] = await screen.findAllByRole('navigation', { name: 'Main' });
    const planning = within(sidebar).getByRole('button', { name: 'Planning' });
    expect(within(sidebar).queryByRole('link', { name: 'Budget' })).not.toBeInTheDocument();
    await user.click(planning);
    expect(planning).toHaveAttribute('aria-expanded', 'true');
    expect(within(sidebar).getByRole('link', { name: 'Budget' })).toHaveAttribute('href', '/app/budget');
    await user.click(within(sidebar).getByRole('button', { name: 'Money' }));
    expect(within(sidebar).queryByRole('link', { name: 'Insights' })).not.toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem('saathi.nav.sections')!)).toMatchObject({ money: false, plan: true });

    unmount();
    renderAt('/app');
    const [again] = await screen.findAllByRole('navigation', { name: 'Main' });
    expect(within(again).getByRole('button', { name: 'Planning' })).toHaveAttribute('aria-expanded', 'true');
    expect(within(again).getByRole('button', { name: 'Money' })).toHaveAttribute('aria-expanded', 'false');
    expect(within(again).getByRole('link', { name: 'What if' })).toHaveAttribute('href', '/app/plan');
  });

  it("the current page's section opens by itself", async () => {
    localStorage.setItem('saathi.nav.sections', JSON.stringify({ money: false, plan: false, recover: false }));
    fakeApi(SIGNED_IN);
    const { router } = renderAt('/app/recover');
    const [sidebar] = await screen.findAllByRole('navigation', { name: 'Main' });
    expect(within(sidebar).getByRole('button', { name: 'Borrow & recover' })).toHaveAttribute('aria-expanded', 'true');
    expect(within(sidebar).getByRole('link', { name: 'Money back' })).toHaveAttribute('aria-current', 'page');
    expect(within(sidebar).getByRole('button', { name: 'Planning' })).toHaveAttribute('aria-expanded', 'false');

    await act(() => router.navigate('/app/reviews/2026-11'));
    expect(within(sidebar).getByRole('button', { name: 'Planning' })).toHaveAttribute('aria-expanded', 'true');
    expect(within(sidebar).getByRole('link', { name: 'Monthly review' })).toHaveAttribute('aria-current', 'page');
  });

  it('the icon rail shows every page as a named icon with a tooltip', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app');
    const [, rail] = await screen.findAllByRole('navigation', { name: 'Main' });
    await waitFor(() =>
      expect(within(rail).getAllByRole('link').map((link) => link.getAttribute('aria-label'))).toEqual([
        'Home',
        'Ask Saathi',
        'Alerts (10)',
        'Cases',
        'Family',
        'Insights',
        'Transactions',
        'Subscriptions',
        'Statements',
        'Goals',
        'Budget',
        'What if',
        'Money profile',
        'Monthly review',
        'Compare loans',
        'Money back',
      ]),
    );
    expect(within(rail).queryByRole('button')).not.toBeInTheDocument();
    const budget = within(rail).getByRole('link', { name: 'Budget' });
    await user.hover(budget);
    expect(screen.getByRole('tooltip')).toHaveTextContent('Budget');
    await user.unhover(budget);
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    act(() => within(rail).getByRole('link', { name: 'Cases' }).focus());
    expect(screen.getByRole('tooltip')).toHaveTextContent('Cases');
  });

  it("the sidebar's user card opens the account menu: settings, consents, help and log out", async () => {
    const calls = fakeApi({ ...SIGNED_IN, 'POST /auth/logout': undefined });
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    const [card] = await screen.findAllByRole('button', { name: /, account menu$/ });
    await user.click(card);
    const menu = screen.getByRole('menu', { name: /, account menu$/ });
    expect(within(menu).getAllByRole('menuitem').map((item) => item.textContent)).toEqual([
      'Settings',
      'Data and consents',
      'Language',
      'Help and support',
      'Log out',
    ]);
    expect(within(menu).getAllByRole('menuitem')[0]).toHaveFocus();
    await user.click(within(menu).getByRole('menuitem', { name: 'Data and consents' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/consents'));
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();

    await user.click(card);
    await user.click(within(screen.getByRole('menu')).getByRole('menuitem', { name: 'Help and support' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/help'));

    await user.click(card);
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
    expect(card).toHaveFocus();

    await user.click(card);
    await user.click(within(screen.getByRole('menu')).getByRole('menuitem', { name: 'Log out' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/'));
    expect(calls.some((call) => call.path === '/auth/logout')).toBe(true);
  });

  it("the tab bar's More opens the other pages, grouped like the sidebar", async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    const tabs = (await screen.findAllByRole('navigation', { name: 'Main' }))[2];
    expect(within(tabs).getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual(['/app', '/app/alerts', '/app/assistant', '/app/family']);
    await user.click(within(tabs).getByRole('button', { name: 'More' }));
    const sheet = screen.getByRole('dialog', { name: 'More' });
    expect(within(sheet).getAllByRole('group').map((group) => group.getAttribute('aria-label'))).toEqual([
      null,
      'Money',
      'Planning',
      'Borrow & recover',
      'Account',
    ]);
    expect(within(within(sheet).getByRole('group', { name: 'Account' })).getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual([
      '/app/consents',
      '/app/settings',
      '/app/help',
    ]);
    await user.click(within(sheet).getByRole('link', { name: 'Compare loans' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/loans'));
    expect(screen.queryByRole('dialog', { name: 'More' })).not.toBeInTheDocument();
  });

  it('opens search with Ctrl K and jumps to a page', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    await screen.findAllByRole('navigation', { name: 'Main' });
    await user.keyboard('{Control>}k{/Control}');
    const palette = screen.getByRole('dialog', { name: 'Search or jump to…' });
    await user.type(within(palette).getByRole('combobox'), 'consents');
    expect(within(palette).getByRole('option', { name: /Data and consents/ })).toHaveAttribute('aria-selected', 'true');
    await user.keyboard('{Enter}');
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/consents'));
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Data and consents');
  });

  it('Home and search lead to Compare loans and Can I afford it?', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    const tools = (await screen.findByRole('heading', { name: 'Money tools' })).closest('section')!;
    expect(within(tools).getByRole('link', { name: /^Can I afford it\?/ })).toHaveAttribute('href', '/app/afford');
    expect(within(tools).getByRole('link', { name: /^Compare loans/ })).toHaveAttribute('href', '/app/loans');

    await user.keyboard('{Control>}k{/Control}');
    const pages = within(screen.getByRole('dialog', { name: 'Search or jump to…' })).getByRole('group', { name: 'Pages' });
    expect(within(pages).getByRole('option', { name: 'Compare loans' })).toBeInTheDocument();
    await user.click(within(pages).getByRole('option', { name: 'Can I afford it?' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/afford'));
    expect(await screen.findByRole('heading', { level: 1, name: 'Can I afford it?' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Can I afford it?');
  });

  it('first-run Home also offers the money tools', async () => {
    fakeApi(NEW_USER);
    renderAt('/app');
    const tools = (await screen.findByRole('heading', { name: 'Money tools' })).closest('section')!;
    expect(within(tools).getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual(['/app/afford', '/app/loans']);
  });

  it('lists actions such as Start Money SOS in search', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app');
    await user.click((await screen.findAllByRole('button', { name: 'Search or jump to…' }))[0]);
    const actions = screen.getByRole('group', { name: 'Actions' });
    expect(within(actions).getByRole('option', { name: 'Start Money SOS' })).toBeInTheDocument();
    expect(within(actions).getByRole('option', { name: 'Report a scam' })).toBeInTheDocument();
  });

  it('acting for Baba shows a night banner and preselects Baba for Money SOS', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    await user.click(await screen.findByRole('button', { name: /Acting for: You/ }));
    await user.click(screen.getByRole('menuitemradio', { name: 'Baba' }));
    expect(screen.getByRole('button', { name: /Acting for: Baba/ })).toBeInTheDocument();
    expect(screen.getByText('Money SOS and new appeals will be for Baba.')).toBeInTheDocument();

    await act(() => router.navigate('/app/sos'));
    expect(await screen.findByRole('radio', { name: /Baba/ })).toBeChecked();

    await user.click(screen.getByRole('button', { name: 'Switch back to you' }));
    expect(screen.getByRole('button', { name: /Acting for: You/ })).toBeInTheDocument();
  });

  it('the first Tab reaches the skip link; moving to another page puts focus on the content', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    await screen.findAllByRole('navigation', { name: 'Main' });
    await user.tab();
    expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveFocus();

    await act(() => router.navigate('/app/help'));
    expect(document.getElementById('main')).toHaveFocus();
  });

  it('the bell opens a drawer of alerts that closes on Esc', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app');
    await user.click(await screen.findByRole('button', { name: 'Notifications, 10 unread' }));
    const drawer = screen.getByRole('dialog', { name: 'Notifications' });
    expect(within(drawer).getByRole('link', { name: /EMI on 5th may bounce/ })).toHaveAttribute('href', expect.stringMatching(/^\/app\/alerts\?id=/));
    expect(within(drawer).getByRole('link', { name: 'All alerts' })).toHaveAttribute('href', '/app/alerts');
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog', { name: 'Notifications' })).not.toBeInTheDocument();
  });

  it('the profile menu has the §9 items and logs out', async () => {
    const calls = fakeApi({ ...SIGNED_IN, 'POST /auth/logout': undefined });
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    await user.click(await screen.findByRole('button', { name: 'Profile menu' }));
    const menu = screen.getByRole('menu', { name: 'Profile menu' });
    expect(within(menu).getByText('+91 ••••• 0101')).toBeInTheDocument();
    expect(within(menu).getAllByRole('menuitem').map((item) => item.textContent)).toEqual([
      'Settings',
      'Data and consents',
      'Language',
      'Help and support',
      'Log out',
    ]);
    await user.click(within(menu).getByRole('menuitem', { name: 'Log out' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/'));
    expect(calls.some((call) => call.path === '/auth/logout')).toBe(true);
  });

  it(`signs out after ${config.idleMinutes} idle minutes, unless another tab was active`, async () => {
    const calls = fakeApi({ ...SIGNED_IN, 'POST /auth/logout': undefined });
    renderAt('/app/alerts');
    await screen.findAllByRole('navigation', { name: 'Main' });
    // Let the page finish loading (its lazy content and first queries) before the clock is moved.
    await act(() => new Promise((resolve) => setTimeout(resolve, 300)));
    const start = Date.now();
    const later = start + config.idleMinutes * 60_000 + 1000;
    const clock = vi.spyOn(Date, 'now').mockReturnValue(later);

    localStorage.setItem('saathi.lastActive', String(later - 5000));
    act(() => void document.dispatchEvent(new Event('visibilitychange')));
    expect(calls.some((call) => call.path === '/auth/logout')).toBe(false);

    localStorage.setItem('saathi.lastActive', String(start));
    act(() => void document.dispatchEvent(new Event('visibilitychange')));
    expect(
      await screen.findByRole('heading', { name: "You've been signed out to keep your account safe" }, { timeout: 4000 }),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Log in again' })).toHaveAttribute('href', `/login?next=${encodeURIComponent('/app/alerts')}`);
    expect(calls.some((call) => call.path === '/auth/logout')).toBe(true);
    clock.mockRestore();
  });

  it('Help gathers support contacts and the emergency tools', async () => {
    fakeApi(SIGNED_IN);
    renderAt('/app/help');
    expect(await screen.findByRole('heading', { level: 1, name: 'Help and support' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Report a scam/ })).toHaveAttribute('href', '/app/scam');
    expect(screen.getByRole('link', { name: /Cashless hospitals/ })).toHaveAttribute('href', '/app/hospitals');
    expect(screen.getByRole('link', { name: /Emergency vault/ })).toHaveAttribute('href', '/app/vault');
  });
});

describe('first-run home', () => {
  it('shows the setup checklist, the readiness empty state and Money SOS', async () => {
    fakeApi(NEW_USER);
    renderAt('/app');
    expect(await screen.findByRole('heading', { level: 1, name: 'Welcome to Saathi, Rahul' })).toBeInTheDocument();
    expect(screen.getByText('1 of 3 done', { selector: 'span' })).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: '1 of 3 done' })).toHaveAttribute('aria-valuenow', '1');
    expect(screen.getByRole('link', { name: 'Link accounts' })).toHaveAttribute('href', '/app/consents');
    expect(screen.getByRole('link', { name: 'Add family' })).toHaveAttribute('href', '/app/family');
    expect(screen.getByRole('img', { name: 'Link accounts to see your score' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Money SOS works right away' })).toBeInTheDocument();
  });

  it('can be hidden for good, which shows the dashboard', async () => {
    fakeApi(NEW_USER);
    const user = userEvent.setup();
    renderAt('/app');
    await user.click(await screen.findByRole('button', { name: 'Hide setup and show the dashboard' }));
    expect(screen.getByRole('heading', { level: 1, name: /^Good (morning|afternoon|evening), Rahul$/ })).toBeInTheDocument();
    expect(await screen.findByText('Link a bank account to see your next 14 days.', { exact: false })).toBeInTheDocument();
  });
});

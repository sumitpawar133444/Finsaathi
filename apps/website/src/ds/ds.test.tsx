import { act, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { House, Settings } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { I18nProvider } from '../i18n/I18nProvider';
import {
  ActingForSwitch,
  CommandPalette,
  FAQ,
  formatPhone,
  HeroDemoPhone,
  LanguageToggle,
  Ledger,
  OtpInput,
  phoneDigits,
  PhoneField,
  ProfileMenu,
  ProofLedger,
  ReadinessRing,
  ScrollStory,
  SetupChecklist,
  SiteHeader,
  useCommandShortcut,
} from './index';

function wrap(ui: ReactNode) {
  return render(
    <I18nProvider locale="en">
      <MemoryRouter>{ui}</MemoryRouter>
    </I18nProvider>,
  );
}

const realMatchMedia = window.matchMedia;
function mediaMatching(match: (query: string) => boolean) {
  window.matchMedia = ((query: string) =>
    ({ matches: match(query), media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList);
}
afterEach(() => {
  window.matchMedia = realMatchMedia;
  document.body.style.overflow = '';
});

describe('PhoneField', () => {
  it('normalises what people type or paste', () => {
    expect(phoneDigits('+91 98220 41763')).toBe('9822041763');
    expect(phoneDigits('919822041763')).toBe('9822041763');
    expect(phoneDigits('09822041763')).toBe('9822041763');
    expect(formatPhone('9822041763')).toBe('98220 41763');
    expect(formatPhone('98220')).toBe('98220');
  });

  it('shows +91, formats the number and reports digits only', async () => {
    const changes: string[] = [];
    function Field() {
      const [value, setValue] = useState('');
      return (
        <PhoneField
          value={value}
          onChange={(digits) => {
            changes.push(digits);
            setValue(digits);
          }}
        />
      );
    }
    wrap(<Field />);
    const input = screen.getByRole('textbox', { name: 'Mobile number' });
    await userEvent.type(input, '9822041763');
    expect(input).toHaveValue('98220 41763');
    expect(changes.at(-1)).toBe('9822041763');
    expect(screen.getByText('+91')).toBeInTheDocument();
  });
});

describe('OtpInput', () => {
  function Code({ onComplete, error }: { onComplete?: (code: string) => void; error?: string }) {
    const [value, setValue] = useState('');
    return <OtpInput value={value} onChange={setValue} onComplete={onComplete} error={error} />;
  }

  it('moves on as you type and completes on the sixth digit', async () => {
    const done = vi.fn();
    wrap(<Code onComplete={done} />);
    const boxes = screen.getAllByRole('textbox');
    expect(boxes).toHaveLength(6);
    await userEvent.click(boxes[0]);
    await userEvent.keyboard('48129');
    expect(boxes[4]).toHaveValue('9');
    expect(boxes[5]).toHaveFocus();
    await userEvent.keyboard('3');
    expect(done).toHaveBeenCalledWith('481293');
  });

  it('Backspace on an empty box goes back and clears the previous digit', async () => {
    wrap(<Code />);
    const boxes = screen.getAllByRole('textbox');
    await userEvent.click(boxes[0]);
    await userEvent.keyboard('48');
    expect(boxes[2]).toHaveFocus();
    await userEvent.keyboard('{Backspace}');
    expect(boxes[1]).toHaveFocus();
    expect(boxes[1]).toHaveValue('');
  });

  it('paste fills every box', async () => {
    const done = vi.fn();
    wrap(<Code onComplete={done} />);
    const boxes = screen.getAllByRole('textbox');
    await userEvent.click(boxes[2]);
    await userEvent.paste('481 293');
    expect(boxes.map((box) => (box as HTMLInputElement).value).join('')).toBe('481293');
    expect(done).toHaveBeenCalledWith('481293');
  });

  it('shows the error on every box', () => {
    wrap(<Code error="That code didn't match. Check the SMS and try again." />);
    expect(screen.getAllByRole('textbox')[0]).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('alert')).toHaveTextContent("That code didn't match.");
  });
});

describe('SiteHeader and MobileMenu', () => {
  const links = [
    { href: '#how', label: 'How it works' },
    { href: '#faq', label: 'FAQ' },
  ];

  it('opens a full-screen menu that traps focus, locks scroll and closes on Esc', async () => {
    const user = userEvent.setup();
    wrap(<SiteHeader links={links} ctaHref="#get" />);
    const button = screen.getByRole('button', { name: 'Open menu' });
    await user.click(button);
    const menu = screen.getByRole('dialog', { name: 'Menu' });
    expect(document.body.style.overflow).toBe('hidden');
    expect(within(menu).getByRole('button', { name: 'Close' })).toHaveFocus();

    expect(within(menu).getByRole('link', { name: 'Get the app' })).toBeInTheDocument();
    // Tab from the last control wraps back inside the sheet.
    within(menu).getByRole('link', { name: 'Log in' }).focus();
    await user.tab();
    expect(within(menu).getByRole('link', { name: 'FinSaathi (Home)' })).toHaveFocus();

    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(document.body.style.overflow).toBe('');
    expect(button).toHaveFocus();
  });

  it('a link tap closes the menu', async () => {
    const user = userEvent.setup();
    wrap(<SiteHeader links={links} ctaHref="#get" />);
    await user.click(screen.getByRole('button', { name: 'Open menu' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('link', { name: 'FAQ' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});

describe('CommandPalette', () => {
  function Palette({ onPick }: { onPick: (id: string) => void }) {
    const [open, setOpen] = useState(false);
    useCommandShortcut(() => setOpen(true));
    return (
      <CommandPalette
        open={open}
        onClose={() => setOpen(false)}
        items={[
          { id: 'home', group: 'pages', label: 'Home', icon: House, onSelect: () => onPick('home') },
          { id: 'settings', group: 'pages', label: 'Settings', icon: Settings, onSelect: () => onPick('settings') },
          { id: 'case', group: 'cases', label: "Aai's surgery", onSelect: () => onPick('case') },
          { id: 'sos', group: 'actions', label: 'Start Money SOS', onSelect: () => onPick('sos') },
        ]}
      />
    );
  }

  it('opens on Ctrl K, filters, moves with arrows and runs on Enter', async () => {
    const user = userEvent.setup();
    const picked = vi.fn();
    wrap(<Palette onPick={picked} />);
    await user.keyboard('{Control>}k{/Control}');
    const input = screen.getByRole('combobox');
    expect(input).toHaveFocus();
    expect(screen.getAllByRole('option')).toHaveLength(4);
    await user.type(input, 's');
    expect(screen.getAllByRole('option').map((option) => option.textContent)).toEqual(['Settings', "Aai's surgery", 'Start Money SOS']);
    await user.keyboard('{ArrowDown}{ArrowDown}{Enter}');
    expect(picked).toHaveBeenCalledWith('sos');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('says when nothing matches and closes on Esc', async () => {
    const user = userEvent.setup();
    wrap(<Palette onPick={() => undefined} />);
    await user.keyboard('{Control>}k{/Control}');
    await user.type(screen.getByRole('combobox'), 'zzz');
    expect(screen.getByText('Nothing matches "zzz".')).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});

describe('ProfileMenu', () => {
  it('is a keyboard menu with Log out last and separate', async () => {
    const user = userEvent.setup();
    const logout = vi.fn();
    wrap(
      <ProfileMenu
        user={{ name: 'Rahul Deshmukh', phone: '+91 ••••• 0101' }}
        items={[{ label: 'Settings', icon: Settings, onSelect: () => undefined }]}
        onLogout={logout}
      />,
    );
    const trigger = screen.getByRole('button', { name: 'Profile menu' });
    await user.click(trigger);
    const menu = screen.getByRole('menu');
    expect(within(menu).getByText('+91 ••••• 0101')).toBeInTheDocument();
    const items = within(menu).getAllByRole('menuitem');
    expect(items.map((item) => item.textContent)).toEqual(['Settings', 'Log out']);
    expect(items[0]).toHaveFocus();
    await user.keyboard('{ArrowDown}');
    expect(items[1]).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
    await user.click(trigger);
    await user.click(screen.getByRole('menuitem', { name: 'Log out' }));
    expect(logout).toHaveBeenCalled();
  });
});

describe('ledgers', () => {
  it('Ledger shows numbered sources and the real gap', () => {
    wrap(
      <Ledger
        lines={[
          { label: 'Surgery estimate', value: '₹1,60,000', source: 1 },
          { label: 'Cashless approved', value: '− ₹1,10,000', source: 2, tone: 'covered' },
        ]}
        total={{ label: 'Real gap', value: '₹30,000' }}
      />,
    );
    expect(screen.getByText('Real gap').nextSibling).toHaveTextContent('₹30,000');
    expect(screen.getByText('1').tagName).toBe('SUP');
  });

  it('ProofLedger lights a line and its source together, from the marker or the card', async () => {
    const user = userEvent.setup();
    wrap(
      <ProofLedger
        markerLabel={(n) => `Source ${n}`}
        lines={[{ id: 'est', label: 'Surgery estimate', value: '₹1,60,000', source: 's1' }]}
        total={{ label: 'Real gap', value: '₹30,000' }}
        sources={[{ id: 's1', n: 1, title: 'Hospital estimate', body: 'Total line' }]}
      />,
    );
    const marker = screen.getByRole('button', { name: 'Source 1' });
    const card = screen.getByText('Hospital estimate').closest('li')!;
    expect(marker).toHaveAttribute('aria-describedby', card.id);
    await user.tab();
    expect(marker).toHaveFocus();
    expect(card.className).toContain('border-cyan-ink');
    expect(screen.getByText('Surgery estimate').closest('div')!.className).toContain('bg-site-wash');
    await user.tab();
    expect(card).toHaveFocus();
    expect(card.className).toContain('border-cyan-ink');
  });
});

describe('small pieces', () => {
  it('ActingForSwitch moves with the arrow keys', async () => {
    const user = userEvent.setup();
    function Switch() {
      const [value, setValue] = useState('me');
      return (
        <ActingForSwitch
          label="Acting for"
          value={value}
          onChange={setValue}
          options={[
            { id: 'me', label: 'Me' },
            { id: 'baba', label: 'Baba', avatar: 'baba' },
          ]}
        />
      );
    }
    wrap(<Switch />);
    const me = screen.getByRole('radio', { name: 'Me' });
    expect(me).toHaveAttribute('aria-checked', 'true');
    me.focus();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('radio', { name: /Baba/ })).toHaveAttribute('aria-checked', 'true');
    expect(screen.getByRole('radio', { name: /Baba/ })).toHaveFocus();
  });

  it('LanguageToggle uses aria-pressed and native-script labels', async () => {
    const user = userEvent.setup();
    const changed = vi.fn();
    wrap(<LanguageToggle value="en" onChange={changed} />);
    expect(screen.getByRole('button', { name: 'English' })).toHaveAttribute('aria-pressed', 'true');
    const marathi = screen.getByRole('button', { name: 'मराठी' });
    expect(marathi).toHaveAttribute('lang', 'mr');
    await user.click(marathi);
    expect(changed).toHaveBeenCalledWith('mr');
  });

  it('FAQ opens the first question only', () => {
    wrap(
      <FAQ
        items={[
          { question: 'One?', answer: 'First.' },
          { question: 'Two?', answer: 'Second.' },
        ]}
      />,
    );
    const details = document.querySelectorAll('details');
    expect([details[0].open, details[1].open]).toEqual([true, false]);
  });

  it('SetupChecklist counts what is done', () => {
    wrap(
      <SetupChecklist
        title="Set up Saathi"
        tasks={[
          { id: 'a', title: 'Verify your mobile number', body: 'Done just now', done: true },
          { id: 'b', title: 'Link accounts', body: '…', done: false },
          { id: 'c', title: 'Add family', body: '…', done: false },
        ]}
      />,
    );
    expect(screen.getByRole('progressbar', { name: '1 of 3 done' })).toHaveAttribute('aria-valuenow', '1');
  });

  it('ReadinessRing shows a dash before there is a score', () => {
    wrap(<ReadinessRing score={null} label="Link accounts to see your score" />);
    expect(screen.getByRole('img', { name: 'Link accounts to see your score' })).toHaveTextContent('—');
  });
});

describe('motion and layout', () => {
  const script = {
    who: ['Me', 'Baba'] as [string, string],
    phrase: 'Aai ki surgery hai.',
    checks: ['Read the hospital estimate'],
    title: "Here's the plan",
    lines: [{ label: 'Surgery estimate', value: '₹1,60,000', source: 1 }],
    total: { label: 'Real gap', from: 160000, to: 30000 },
    recommendation: { title: 'Claim + ₹30,000 plan', body: 'Pay back over 3 months.' },
    approveLabel: 'Approve plan',
  };

  it('HeroDemoPhone shows the finished plan with reduced motion and announces the transcript', () => {
    mediaMatching((query) => query.includes('reduce'));
    wrap(<HeroDemoPhone script={script} />);
    expect(screen.getByText('₹30,000')).toBeInTheDocument();
    expect(screen.getByText('Claim + ₹30,000 plan')).toBeInTheDocument();
    const live = document.querySelector('[aria-live="polite"]');
    expect(live).toHaveTextContent('Aai ki surgery hai.');
  });

  it('HeroDemoPhone types the transcript when motion is allowed', () => {
    vi.useFakeTimers();
    mediaMatching(() => false);
    wrap(<HeroDemoPhone script={script} />);
    act(() => {
      vi.advanceTimersByTime(38 * 4);
    });
    const typed = document.querySelector('p.font-display')!.textContent ?? '';
    expect(typed.length).toBeGreaterThan(0);
    expect(typed.length).toBeLessThan(script.phrase.length);
    vi.useRealTimers();
  });

  it('ScrollStory renders each screen inline for 900px and below, and a sticky phone above', () => {
    wrap(
      <ScrollStory
        steps={[
          { kicker: 'Prepare', title: 'Know your gaps', body: 'Body', bullets: ['One'], screen: <p>Screen A</p> },
          { kicker: 'Detect', title: 'Hear about trouble', body: 'Body', bullets: ['Two'], screen: <p>Screen B</p> },
        ]}
      />,
    );
    const inline = document.querySelectorAll('[data-story-inline]');
    expect(inline).toHaveLength(2);
    expect(inline[0]).toHaveTextContent('Screen A');
    expect(inline[1]).toHaveTextContent('Screen B');
    expect(inline[0]).toHaveClass('hidden', 'max-menu:grid');
    expect(document.querySelector('.sticky')).toHaveClass('max-menu:hidden');
  });
});
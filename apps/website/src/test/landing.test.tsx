import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { hydrateRoot } from 'react-dom/client';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { makeQueryClient, Providers, routes } from '../App';
import { render as prerender } from '../prerender/entry';
import { fakeApi, renderAt, status } from './harness';

const SECTIONS = [
  'Every money emergency has three chapters. Most apps show up for one.',
  'One companion, before, during and after.',
  'Every rupee shows where it came from.',
  'Help your parents without asking for their passwords.',
  'Your data, your switch.',
  'Saathi for business',
  'Questions people ask',
  "Next time life happens, you'll know what to do.",
];

describe('landing page', () => {
  it('has the hero, every §6 section, the header links and the footer', async () => {
    fakeApi({ 'POST /auth/refresh': status(401) });
    renderAt('/');
    expect(await screen.findByRole('heading', { level: 1, name: /Life happened\?\s*Tell Saathi\./ })).toBeInTheDocument();
    for (const title of SECTIONS) expect(screen.getByRole('heading', { level: 2, name: title })).toBeInTheDocument();

    const nav = screen.getByRole('navigation', { name: 'Main' });
    const hrefs = within(nav).getAllByRole('link').map((link) => link.getAttribute('href'));
    expect(hrefs).toEqual(['#how', '#family', '#security', '#business', '#faq']);
    for (const id of ['how', 'proof', 'family', 'security', 'business', 'faq', 'get', 'contact']) {
      expect(document.getElementById(id), id).not.toBeNull();
    }
    expect(screen.getByRole('contentinfo')).toBeInTheDocument();
    expect(document.title).toBe('FinSaathi — Life happened? Tell Saathi.');
  });

  it('answers FAQs in native disclosures, so they open without JavaScript', async () => {
    fakeApi({ 'POST /auth/refresh': status(401) });
    const user = userEvent.setup();
    renderAt('/');
    const question = await screen.findByText('Does Saathi lend money or sell insurance?');
    const details = question.closest('details')!;
    expect(document.querySelectorAll('#faq details')).toHaveLength(6);
    expect(details.open).toBe(false);
    await user.click(question);
    expect(details.open).toBe(true);
  });

  it('switches to Hindi from the footer', async () => {
    fakeApi({ 'POST /auth/refresh': status(401) });
    const user = userEvent.setup();
    renderAt('/');
    const footer = await screen.findByRole('contentinfo');
    await user.click(within(footer).getByRole('button', { name: 'हिंदी' }));
    expect(await screen.findByRole('heading', { level: 1, name: /मुसीबत आई\?\s*साथी को बताइए।/ })).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('hi');
    expect(localStorage.getItem('saathi.locale')).toBe('hi');
  });

  it('prerenders log in, including its lazily loaded page', async () => {
    const html = await prerender('/login');
    for (const text of ['Welcome back.', 'Log in to FinSaathi', 'Send code', 'Mobile number']) expect(html).toContain(text);
  });

  // Only "/" here: hydrating a lazily loaded page in the same process that prerendered it shares React's lazy state
  // between the two renderers, which never happens in production (/login is checked in a browser instead).
  it.each([['/', ['Life happened?', 'id="faq"', 'Approve plan']]])(
    'prerenders %s to HTML that hydrates without a mismatch',
    async (path, expected) => {
    fakeApi({ 'POST /auth/refresh': status(401) });
    const html = await prerender(path);
    // The landing demo phone is prerendered on its finished plan, so it reads right with JavaScript off.
    for (const text of expected) expect(html).toContain(text);

    const container = document.createElement('div');
    container.innerHTML = html;
    document.body.append(container);
    const onRecoverableError = vi.fn();
    const root = await act(async () =>
      hydrateRoot(
        container,
        <Providers client={makeQueryClient()} startLocale="en">
          <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
        </Providers>,
        { onRecoverableError },
      ),
    );
    // Lazy pages finish loading and hydrate too.
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(onRecoverableError).not.toHaveBeenCalled();
    expect(container.querySelector('h2')?.textContent ?? container.querySelector('h1')?.textContent).toBeTruthy();
    act(() => root.unmount());
    container.remove();
    },
  );
});

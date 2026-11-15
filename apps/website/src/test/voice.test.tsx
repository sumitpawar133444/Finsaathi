import { cleanup, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest';

import type { Conversation } from '../api/types';
import { fakeApi, renderAt, SIGNED_IN, status, type Call } from './harness';

// Read-aloud and voice consent (M15). Audio never plays in jsdom: play and pause are spies, and the audio is a few
// synthetic bytes served by the fake POST /speech/speak.
const NOW = '2026-12-02T14:00:00Z';
const REPLY = 'Heads up: your ₹14,200 EMI is due on 5 December.';
const CONVERSATION: Conversation = {
  id: 'c1',
  title: 'EMI',
  intent: 'emi',
  created_at: NOW,
  updated_at: NOW,
  last_message: REPLY,
  messages: [
    { id: 'm1', role: 'user', text: 'Is my EMI ok?', intent: 'emi', created_at: NOW, facts: [], actions: [], card: null },
    { id: 'm2', role: 'saathi', text: REPLY, intent: 'emi', created_at: NOW, facts: [], actions: [], card: null },
  ],
};

function wav(): Response {
  return new Response(new Blob([new Uint8Array([0x52, 0x49, 0x46, 0x46])], { type: 'audio/wav' }), {
    status: 200,
    headers: { 'content-type': 'audio/wav' },
  });
}

function chat(speak: (call: Call) => unknown = () => wav()) {
  return fakeApi({
    ...SIGNED_IN,
    'GET /assistant/conversations': [],
    'GET /assistant/conversations/:id': CONVERSATION,
    'POST /speech/speak': speak,
  });
}

const speaks = (calls: Call[]) => calls.filter((call) => call.path === '/speech/speak').map((call) => call.body);

let play: Mock<() => Promise<void>>;
let pause: Mock<() => void>;

beforeEach(() => {
  play = vi.fn(() => Promise.resolve());
  pause = vi.fn(() => undefined);
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(play);
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(pause);
  URL.createObjectURL = vi.fn(() => 'blob:clip');
  URL.revokeObjectURL = vi.fn();
});

afterEach(() => {
  // Unmount first: a playing clip is paused on the way out, while pause is still a spy.
  cleanup();
  vi.restoreAllMocks();
});

describe('Listen', () => {
  it("reads Saathi's message aloud from an object URL, from the keyboard too, and stops on a second press", async () => {
    localStorage.setItem('saathi.voiceConsent', 'yes');
    const calls = chat();
    const user = userEvent.setup();
    renderAt('/app/assistant/c1');

    const thread = await screen.findByRole('list', { name: 'Conversation with Saathi' });
    const listen = await within(thread).findByRole('button', { name: 'Listen' });
    expect(within(thread).getAllByRole('button', { name: 'Listen' })).toHaveLength(1);
    expect(listen).toHaveAttribute('title', 'Read this message aloud');
    listen.focus();
    await user.keyboard('{Enter}');

    const stop = await within(thread).findByRole('button', { name: 'Stop' });
    expect(stop).toHaveAttribute('aria-pressed', 'true');
    expect(speaks(calls)).toEqual([{ text: REPLY, language: 'en', consent_to_process_voice: true }]);
    expect(URL.createObjectURL).toHaveBeenCalledOnce();
    expect(play).toHaveBeenCalledOnce();

    await user.click(stop);
    expect(await within(thread).findByRole('button', { name: 'Listen' })).toHaveAttribute('aria-pressed', 'false');
    expect(pause).toHaveBeenCalled();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:clip');
  });

  it('asks before the first use; "Not now" sends nothing and "Allow" is remembered', async () => {
    const calls = chat();
    const user = userEvent.setup();
    renderAt('/app/assistant/c1');
    const thread = await screen.findByRole('list', { name: 'Conversation with Saathi' });

    await user.click(await within(thread).findByRole('button', { name: 'Listen' }));
    const dialog = await screen.findByRole('dialog', { name: 'Use your voice with Sarvam AI?' });
    expect(dialog).toHaveTextContent('Saathi sends your recording or the text to Sarvam AI');
    await user.click(within(dialog).getByRole('button', { name: 'Not now' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(speaks(calls)).toEqual([]);
    expect(localStorage.getItem('saathi.voiceConsent')).toBeNull();

    await user.click(within(thread).getByRole('button', { name: 'Listen' }));
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Allow' }));
    await within(thread).findByRole('button', { name: 'Stop' });
    expect(speaks(calls)).toEqual([{ text: REPLY, language: 'en', consent_to_process_voice: true }]);
    expect(localStorage.getItem('saathi.voiceConsent')).toBe('yes');
  });

  it("shows the server's message when read-aloud is unavailable", async () => {
    localStorage.setItem('saathi.voiceConsent', 'yes');
    chat(() =>
      status(503, { detail: { code: 'voice_unavailable', message: 'Voice is not available right now. Please type instead.' } }),
    );
    const user = userEvent.setup();
    renderAt('/app/assistant/c1');
    const thread = await screen.findByRole('list', { name: 'Conversation with Saathi' });
    await user.click(await within(thread).findByRole('button', { name: 'Listen' }));
    expect(await screen.findByText('Voice is not available right now. Please type instead.')).toBeInTheDocument();
    expect(within(thread).getByRole('button', { name: 'Listen' })).toBeEnabled();
    expect(play).not.toHaveBeenCalled();
  });
});

describe('Settings', () => {
  it('shows the voice consent, withdraws it and asks again to give it', async () => {
    localStorage.setItem('saathi.voiceConsent', 'yes');
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app/settings');

    expect(await screen.findByRole('heading', { name: 'Voice with Sarvam AI' })).toBeInTheDocument();
    expect(screen.getByText('Allowed in this browser')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Turn off voice' }));
    expect(await screen.findByText('Not allowed: Saathi asks before using your voice')).toBeInTheDocument();
    expect(localStorage.getItem('saathi.voiceConsent')).toBeNull();

    await user.click(screen.getByRole('button', { name: 'Allow voice' }));
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Allow' }));
    expect(await screen.findByText('Allowed in this browser')).toBeInTheDocument();
    expect(localStorage.getItem('saathi.voiceConsent')).toBe('yes');
  });
});

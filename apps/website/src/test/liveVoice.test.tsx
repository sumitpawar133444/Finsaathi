import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { setLiveVoiceEnvironment } from '../voice/environment';
import { fakeApi, renderAt, SIGNED_IN } from './harness';
import { FakeBrowser } from './voiceFakes';

// Live voice (G1): the website's client for the voice gateway's WS /ws/voice.

let browser: FakeBrowser;

beforeEach(() => {
  browser = new FakeBrowser();
  setLiveVoiceEnvironment(browser);
});

afterEach(() => {
  cleanup();
  setLiveVoiceEnvironment(null);
});

function chatApi() {
  return fakeApi({ ...SIGNED_IN, 'GET /assistant/conversations': [] });
}

describe('Money SOS by live voice', () => {
  it('asks for consent naming Google Gemini, streams the call, shows the transcript and uses what was said', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app/sos');

    await user.click(await screen.findByRole('button', { name: 'Talk to Saathi' }));
    const dialog = await screen.findByRole('dialog', { name: 'Talk to Saathi live with Google Gemini?' });
    expect(dialog).toHaveTextContent('may process it outside India');
    await user.click(within(dialog).getByRole('button', { name: 'Allow' }));

    await waitFor(() => expect(browser.sockets).toHaveLength(1));
    const socket = browser.socket;
    expect(socket.url).toMatch(/^ws:\/\/[^/]+\/ws\/voice$/);
    expect(socket.protocols).toEqual(['saathi.bearer', 'test-access']);
    expect(socket.binaryType).toBe('arraybuffer');

    const panel = screen.getByRole('region', { name: 'Talk to Saathi' });
    expect(within(panel).getByRole('status')).toHaveTextContent('Connecting…');
    browser.speak();
    expect(socket.frames()).toBe(0);

    socket.accept();
    expect(within(panel).getByRole('status')).toHaveTextContent("Listening. Speak whenever you're ready.");
    browser.speak();
    expect(socket.frames()).toBe(1);
    expect((socket.sent[0] as ArrayBuffer).byteLength).toBe(3200);

    socket.json({ type: 'transcript', role: 'user', text: 'Aai hospital mein admit hai', final: true });
    socket.json({ type: 'transcript', role: 'agent', text: 'Aai, ', final: false });
    socket.audio(4800);
    expect(within(panel).getByRole('status')).toHaveTextContent('Saathi is speaking. Talk to interrupt.');
    socket.json({ type: 'transcript', role: 'agent', text: 'hospital ka naam?', final: false });
    socket.json({ type: 'transcript', role: 'agent', text: 'Aai, hospital ka naam?', final: true });
    socket.json({
      type: 'turn_complete',
      timing: { turn: 1, speech_end_to_first_audio_ms: 580, speech_end_source: 'server_vad' },
    });
    expect(browser.played).toEqual([{ bytes: 4800, rate: 24000 }]);

    const transcript = within(panel).getByRole('list');
    expect(within(transcript).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'You: Aai hospital mein admit hai',
      'Saathi: Aai, hospital ka naam?',
    ]);
    expect(within(panel).getByText('Reply started 0.6 s after you stopped')).toBeInTheDocument();

    await user.click(within(panel).getByRole('button', { name: 'Use what I said' }));
    expect(screen.getByRole('textbox', { name: /What happened\?/ })).toHaveValue('Aai hospital mein admit hai');
    expect(screen.getByText('Check this is what you said, then continue.')).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Talk to Saathi' })).not.toBeInTheDocument();
    expect(socket.controls()).toContainEqual({ type: 'close' });
    expect(socket.closedWith).toBe(1000);
  });

  it('times the reply from the end of speech as this device heard it, not counting background noise', async () => {
    localStorage.setItem('saathi.liveVoiceConsent', 'yes');
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app/sos');
    await user.click(await screen.findByRole('button', { name: 'Talk to Saathi' }));
    await waitFor(() => expect(browser.sockets).toHaveLength(1));
    const socket = browser.socket;
    socket.accept();
    const panel = screen.getByRole('region', { name: 'Talk to Saathi' });
    let now = 1000;
    const clock = vi.spyOn(performance, 'now').mockImplementation(() => now);
    try {
      for (let i = 0; i < 5; i++) browser.speak(800); // a noisy corridor: the background level
      browser.speak(9000); // the user's words
      now = 1200;
      browser.speak(9000); // the last loud frame
      now = 1300;
      browser.speak(800); // background again after they stop
      now = 2600;
      socket.audio(4800);
      socket.json({ type: 'turn_complete', timing: { turn: 1, speech_end_to_first_audio_ms: 0 } });
      expect(within(panel).getByText('Reply started 1.4 s after you stopped')).toBeInTheDocument();
    } finally {
      clock.mockRestore();
    }
  });

  it('shows no latency when neither the device nor the gateway timed the turn', async () => {
    localStorage.setItem('saathi.liveVoiceConsent', 'yes');
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app/sos');
    await user.click(await screen.findByRole('button', { name: 'Talk to Saathi' }));
    await waitFor(() => expect(browser.sockets).toHaveLength(1));
    const socket = browser.socket;
    socket.accept();
    browser.speak();
    socket.audio(4800);
    socket.json({ type: 'turn_complete', timing: { turn: 1, speech_end_to_first_audio_ms: 0 } });
    const panel = screen.getByRole('region', { name: 'Talk to Saathi' });
    expect(within(panel).queryByText(/Reply started/)).not.toBeInTheDocument();
  });

  it('sends nothing when consent is declined', async () => {
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app/sos');
    await user.click(await screen.findByRole('button', { name: 'Talk to Saathi' }));
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Not now' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Live voice is off. You can type instead.');
    expect(browser.sockets).toHaveLength(0);
    expect(localStorage.getItem('saathi.liveVoiceConsent')).toBeNull();
  });

  it('says so when the microphone is refused, without opening a connection', async () => {
    localStorage.setItem('saathi.liveVoiceConsent', 'yes');
    browser.micAllowed = false;
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app/sos');
    await user.click(await screen.findByRole('button', { name: 'Talk to Saathi' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Saathi needs the microphone to hear you.');
    expect(browser.sockets).toHaveLength(0);
  });

  it('hides voice where the browser cannot do it', async () => {
    browser.available = false;
    fakeApi(SIGNED_IN);
    renderAt('/app/sos');
    expect(await screen.findByRole('textbox', { name: /What happened\?/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Talk to Saathi' })).not.toBeInTheDocument();
  });
});

describe('Live voice in the Saathi chat', () => {
  beforeEach(() => localStorage.setItem('saathi.liveVoiceConsent', 'yes'));

  async function openVoice() {
    const user = userEvent.setup();
    renderAt('/app/assistant');
    await user.click(await screen.findByRole('button', { name: 'Talk to Saathi' }));
    await waitFor(() => expect(browser.sockets).toHaveLength(1));
    return { user, panel: screen.getByRole('region', { name: 'Talk to Saathi' }) };
  }

  it('stops the agent the moment the user talks over it', async () => {
    chatApi();
    const { panel } = await openVoice();
    browser.socket.accept();
    browser.socket.json({ type: 'transcript', role: 'agent', text: 'Pehle main policy', final: false });
    browser.socket.audio(9600);
    browser.socket.json({ type: 'vad', state: 'speech_start' });
    browser.socket.json({ type: 'interrupted' });

    expect(browser.flushes).toBe(1);
    expect(within(panel).getByRole('status')).toHaveTextContent('Listening.');
    expect(within(panel).getByRole('listitem')).toHaveTextContent('Saathi: Pehle main policy …');
  });

  it('push-to-talk reconnects with vad=manual and sends audio only while held', async () => {
    chatApi();
    const { user, panel } = await openVoice();
    const first = browser.socket;
    first.accept();

    await user.click(within(panel).getByRole('checkbox', { name: 'Push to talk (for noisy places)' }));
    await waitFor(() => expect(browser.sockets).toHaveLength(2));
    expect(first.closedWith).toBe(1000);
    const socket = browser.socket;
    expect(socket.url).toMatch(/\/ws\/voice\?vad=manual$/);
    socket.accept();

    const hold = within(panel).getByRole('button', { name: 'Hold to talk' });
    browser.speak();
    expect(socket.frames()).toBe(0);

    fireEvent.pointerDown(hold, { pointerId: 1 });
    expect(hold).toHaveAttribute('aria-pressed', 'true');
    browser.speak();
    browser.speak();
    fireEvent.pointerUp(hold, { pointerId: 1 });
    browser.speak();

    expect(socket.controls()).toEqual([{ type: 'activity_start' }, { type: 'activity_end' }]);
    expect(socket.frames()).toBe(2);
    expect(socket.sent.map((item) => (typeof item === 'string' ? (JSON.parse(item) as { type: string }).type : 'audio'))).toEqual([
      'activity_start',
      'audio',
      'audio',
      'activity_end',
    ]);

    hold.focus();
    fireEvent.keyDown(hold, { key: ' ' });
    fireEvent.keyUp(hold, { key: ' ' });
    expect(socket.controls()).toHaveLength(4);
  });

  it('puts what was said into the message box', async () => {
    chatApi();
    const { user, panel } = await openVoice();
    browser.socket.accept();
    browser.socket.json({ type: 'transcript', role: 'user', text: 'Is my EMI ok?', final: true });
    await user.click(within(panel).getByRole('button', { name: 'Use what I said' }));
    expect(screen.getByRole('textbox', { name: 'Message Saathi' })).toHaveValue('Is my EMI ok?');
  });

  it.each([
    [1013, "Live voice isn't available right now. You can type instead."],
    [1011, 'Voice stopped because of a problem. Try again, or type instead.'],
    [1006, 'The voice connection dropped. Try again, or type instead.'],
  ])('explains a close with code %i', async (code, message) => {
    chatApi();
    const { panel } = await openVoice();
    if (code !== 1013) browser.socket.accept();
    browser.socket.hangUp(code);
    expect(within(panel).getByRole('alert')).toHaveTextContent(message);
    expect(within(panel).getByRole('button', { name: 'Talk to Saathi' })).toBeInTheDocument();
  });

  it('refreshes the session once when the gateway says not signed in', async () => {
    const calls = chatApi();
    const { panel } = await openVoice();
    browser.socket.hangUp(4401);
    await waitFor(() => expect(browser.sockets).toHaveLength(2));
    expect(calls.filter((call) => call.path === '/auth/refresh').length).toBeGreaterThanOrEqual(2);

    browser.socket.hangUp(4401);
    expect(await within(panel).findByRole('alert')).toHaveTextContent('Sign in again to use voice.');
    expect(browser.sockets).toHaveLength(2);
  });
});

describe('Settings', () => {
  it('shows the live voice consent, withdraws it and asks again to give it', async () => {
    localStorage.setItem('saathi.liveVoiceConsent', 'yes');
    fakeApi(SIGNED_IN);
    const user = userEvent.setup();
    renderAt('/app/settings');

    const card = (await screen.findByRole('heading', { name: 'Live voice with Google Gemini' })).closest('section')!;
    expect(within(card).getByText('Live voice allowed in this browser')).toBeInTheDocument();
    await user.click(within(card).getByRole('button', { name: 'Turn off live voice' }));
    expect(await within(card).findByText('Not allowed: Saathi asks before a live conversation')).toBeInTheDocument();
    expect(localStorage.getItem('saathi.liveVoiceConsent')).toBeNull();

    await user.click(within(card).getByRole('button', { name: 'Allow live voice' }));
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Allow' }));
    expect(await within(card).findByText('Live voice allowed in this browser')).toBeInTheDocument();
    expect(localStorage.getItem('saathi.liveVoiceConsent')).toBe('yes');
  });
});

// Build-time settings (VITE_* in apps/website/.env or the environment). None of them are secrets: everything here
// ships to the browser.

const env = import.meta.env;

export const config = {
  /** Seed, time-travel and "run today's checks" controls. Always on in `vite dev`; never set for production. */
  demoTools: env.DEV || env.VITE_SAATHI_DEMO_TOOLS === 'true',
  /** The Human Saathi helpline, e.g. "1800-000-0000". Empty hides the call button. */
  helpline: (env.VITE_SAATHI_HELPLINE as string | undefined) ?? '',
  /** Where users reach the Grievance Officer. Empty shows "not set up in this build". */
  grievanceEmail: (env.VITE_SAATHI_GRIEVANCE_EMAIL as string | undefined) ?? '',
  /** Store links for the download buttons. Until the apps are published they point back to the download section. */
  androidUrl: (env.VITE_SAATHI_ANDROID_URL as string | undefined) || '#get',
  iosUrl: (env.VITE_SAATHI_IOS_URL as string | undefined) || '#get',
  /**
   * The API's own public origin, e.g. "https://saathi-api.example.run.app". Set it only where the /api proxy cannot
   * carry WebSockets (rewrite-only hosting): the live case timeline then connects straight to the API. Empty keeps every
   * call, WebSockets included, on the same origin under /api.
   */
  apiOrigin: ((env.VITE_SAATHI_API_ORIGIN as string | undefined) ?? '').trim().replace(/\/+$/, ''),
  /**
   * The voice gateway's public origin, for hosts that can't route /ws/voice to it. Empty: the same origin, where the
   * dev proxy, nginx or Firebase Hosting forwards /ws/voice. Another origin must also be allowed by the CSP.
   */
  voiceOrigin: ((env.VITE_SAATHI_VOICE_ORIGIN as string | undefined) ?? '').trim().replace(/\/+$/, ''),
  /** Sign out after this long with no activity in any tab (design system §9: 15 minutes). */
  idleMinutes: Number(env.VITE_SAATHI_IDLE_MINUTES) > 0 ? Number(env.VITE_SAATHI_IDLE_MINUTES) : 15,
};

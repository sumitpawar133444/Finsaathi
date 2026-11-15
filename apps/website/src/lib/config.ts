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
  /** Sign out after this long with no activity in any tab (design system §9: 15 minutes). */
  idleMinutes: Number(env.VITE_SAATHI_IDLE_MINUTES) > 0 ? Number(env.VITE_SAATHI_IDLE_MINUTES) : 15,
};

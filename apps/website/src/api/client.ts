// HTTP to the Saathi 2.0 API. The access token lives only in memory; the refresh token is an HttpOnly cookie the
// page can never read (services/saathi_api/routers/auth.py). Every call sends X-Saathi-Client: web, which is also
// what lets the API use that cookie.

import { config } from '../lib/config';
import type { AuthResult } from './types';

export const API_BASE: string = (import.meta.env.VITE_SAATHI_API_BASE as string | undefined) ?? '/api';
const CLIENT_HEADERS = { 'X-Saathi-Client': 'web' };

/**
 * The API failed with a message that is safe to show. `code` is the reason, e.g. "family_scope" or "otp_locked";
 * `retryAfter` is in seconds (from Retry-After); `attemptsLeft` comes with a wrong sign-in code. `detail` is the
 * body's `detail` as sent, e.g. every field error of a 422; `body` is the whole JSON body (e.g. a 403's
 * `needs_consent`).
 */
export class ApiError extends Error {
  readonly status?: number;
  readonly code?: string;
  readonly offline: boolean;
  readonly retryAfter?: number;
  readonly attemptsLeft?: number;
  readonly detail?: unknown;
  readonly body?: unknown;

  constructor(
    message: string,
    options: {
      status?: number;
      code?: string;
      offline?: boolean;
      retryAfter?: number;
      attemptsLeft?: number;
      detail?: unknown;
      body?: unknown;
    } = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = options.status;
    this.code = options.code;
    this.offline = options.offline ?? false;
    this.retryAfter = options.retryAfter;
    this.attemptsLeft = options.attemptsLeft;
    this.detail = options.detail;
    this.body = options.body;
  }
}

function seconds(value: unknown): number | undefined {
  const n = typeof value === 'number' ? value : typeof value === 'string' ? Number(value) : NaN;
  return Number.isFinite(n) && n >= 0 ? Math.ceil(n) : undefined;
}

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;
let signedOutListener: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

/** Called once when the session can no longer be refreshed. */
export function onSignedOut(listener: (() => void) | null): void {
  signedOutListener = listener;
}

/** Seconds until a JWT expires, read without verifying it (the server verifies). */
export function secondsUntilExpiry(token: string, nowMs = Date.now()): number | null {
  const payload = token.split('.')[1];
  if (!payload) return null;
  try {
    const json = JSON.parse(atob(payload.replace(/-/g, '+').replace(/_/g, '/'))) as { exp?: unknown };
    return typeof json.exp === 'number' ? json.exp - Math.floor(nowMs / 1000) : null;
  } catch {
    return null;
  }
}

export async function errorFrom(response: Response): Promise<ApiError> {
  let message = 'Something went wrong. Please try again.';
  let code: string | undefined;
  let retryAfter = seconds(response.headers.get('Retry-After'));
  let attemptsLeft: number | undefined;
  let detail: unknown;
  let body: unknown;
  try {
    body = await response.json();
    detail = (body as { detail?: unknown } | null)?.detail;
    if (typeof detail === 'string') message = detail;
    else if (Array.isArray(detail) && detail[0] && typeof detail[0] === 'object') {
      message = String((detail[0] as { msg?: unknown }).msg ?? message);
    } else if (detail && typeof detail === 'object') {
      const object = detail as { message?: unknown; code?: unknown; retry_after?: unknown; attempts_left?: unknown };
      message = String(object.message ?? message);
      code = typeof object.code === 'string' ? object.code : undefined;
      retryAfter = seconds(object.retry_after) ?? retryAfter;
      attemptsLeft = seconds(object.attempts_left);
    }
  } catch {
    // Not JSON: keep the generic message.
  }
  if (response.status === 429) message = message || 'Too many tries. Wait a little and try again.';
  return new ApiError(message, { status: response.status, code, retryAfter, attemptsLeft, detail, body });
}

/**
 * The API is starting up or briefly busy, so the same call can simply be made again: a 502 or 504 from the proxy in
 * front of it (a free Render instance takes about a minute to wake), a 503 that is not JSON (the platform, mid-start)
 * or the API's own 503 `busy` (another write held the database). Not `otp_unavailable` or other 503s with a reason.
 */
export function isUnavailable(failure: unknown): boolean {
  if (!(failure instanceof ApiError)) return false;
  if (failure.status === 502 || failure.status === 504) return true;
  return failure.status === 503 && (failure.code === 'busy' || failure.body === undefined);
}

const RETRY_DEFAULT_SECONDS = 3;
const RETRY_MAX_SECONDS = 10;

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/** Runs `call`, and again (up to `attempts` in all) while it fails with `isUnavailable`, waiting Retry-After between. */
export async function retryWhileUnavailable<T>(
  call: () => Promise<T>,
  { attempts = 4, onRetry }: { attempts?: number; onRetry?: (attempt: number) => void } = {},
): Promise<T> {
  for (let attempt = 1; ; attempt += 1) {
    try {
      return await call();
    } catch (failure) {
      if (attempt >= attempts || !isUnavailable(failure)) throw failure;
      onRetry?.(attempt);
      const wait = Math.min((failure as ApiError).retryAfter ?? RETRY_DEFAULT_SECONDS, RETRY_MAX_SECONDS);
      await sleep(wait * 1000);
    }
  }
}

/** Starts waking the API (GET /health) without waiting for it, so it is up by the time someone asks for a code. */
export function wakeServer(): void {
  void fetch(`${API_BASE}/health`, { headers: CLIENT_HEADERS, credentials: 'same-origin' }).catch(() => undefined);
}

async function send(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(`${API_BASE}${path}`, { credentials: 'same-origin', ...init });
  } catch {
    throw new ApiError("Can't reach Saathi. Check your connection and try again.", { offline: true });
  }
}

/** Swap the refresh cookie for a new access token. Concurrent callers share one request. */
/** The API's readable `saathi_session=1` cookie: there is a refresh cookie worth trying. */
function hasSessionHint(): boolean {
  return typeof document !== 'undefined' && /(?:^|;\s*)saathi_session=1(?:;|$)/.test(document.cookie);
}

export function refreshSession(): Promise<boolean> {
  // Anonymous visitors have nothing to refresh: skip the call (and the 401 it would log in the console).
  if (accessToken === null && !hasSessionHint()) return Promise.resolve(false);
  refreshing ??= (async () => {
    try {
      const response = await send('/auth/refresh', { method: 'POST', headers: CLIENT_HEADERS });
      if (!response.ok) {
        if (response.status === 401) {
          const hadSession = accessToken !== null;
          accessToken = null;
          if (hadSession) signedOutListener?.();
        }
        return false;
      }
      accessToken = ((await response.json()) as AuthResult).access_token;
      return true;
    } catch {
      return false;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

export interface RequestOptions {
  body?: unknown;
  form?: FormData;
  query?: Record<string, string | number | boolean | null | undefined>;
  auth?: boolean;
  signal?: AbortSignal;
}

function url(path: string, query?: RequestOptions['query']): string {
  if (!query) return path;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== null && value !== undefined) params.set(key, String(value));
  }
  const text = params.toString();
  return text ? `${path}?${text}` : path;
}

/** A 401 `signature` is the API refusing a passkey, not an expired session; resending would reuse a spent challenge. */
async function refusedSignature(response: Response): Promise<boolean> {
  try {
    const body = (await response.clone().json()) as { detail?: { code?: unknown } } | null;
    return body?.detail?.code === 'signature';
  } catch {
    return false;
  }
}

async function authorised(method: string, path: string, options: RequestOptions, retried = false): Promise<Response> {
  const auth = options.auth ?? true;
  if (auth && accessToken) {
    const left = secondsUntilExpiry(accessToken);
    if (left !== null && left < 30) await refreshSession();
  }
  const headers: Record<string, string> = { ...CLIENT_HEADERS, Accept: 'application/json' };
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let body: BodyInit | undefined;
  if (options.form) body = options.form;
  else if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(options.body);
  }
  const response = await send(url(path, options.query), { method, headers, body, signal: options.signal });
  if (response.status === 401 && auth && !retried && !(await refusedSignature(response)) && (await refreshSession())) {
    return authorised(method, path, options, true);
  }
  return response;
}

export async function request<T>(method: string, path: string, options: RequestOptions = {}): Promise<T> {
  const response = await authorised(method, path, options);
  if (!response.ok) throw await errorFrom(response);
  if (response.status === 204) return undefined as T;
  const type = response.headers.get('content-type') ?? '';
  return (type.includes('json') ? await response.json() : await response.text()) as T;
}

function sendWithProgress(path: string, form: FormData, onProgress?: (share: number) => void): Promise<Response> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_BASE}${path}`);
    const headers: Record<string, string> = { ...CLIENT_HEADERS, Accept: 'application/json' };
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
    for (const [name, value] of Object.entries(headers)) xhr.setRequestHeader(name, value);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) onProgress?.(Math.min(1, event.loaded / event.total));
    };
    xhr.onload = () => {
      const empty = xhr.status === 204 || xhr.status === 205;
      const responseHeaders = new Headers();
      for (const name of ['content-type', 'retry-after']) {
        const value = xhr.getResponseHeader(name);
        if (value) responseHeaders.set(name, value);
      }
      resolve(new Response(empty ? null : xhr.responseText, { status: xhr.status, headers: responseHeaders }));
    };
    xhr.onerror = () => reject(new ApiError("Can't reach Saathi. Check your connection and try again.", { offline: true }));
    xhr.send(form);
  });
}

/** A multipart POST that reports how much of the file has gone up (0 to 1), which fetch cannot. */
export async function requestUpload<T>(path: string, form: FormData, onProgress?: (share: number) => void): Promise<T> {
  if (accessToken) {
    const left = secondsUntilExpiry(accessToken);
    if (left !== null && left < 30) await refreshSession();
  }
  let response = await sendWithProgress(path, form, onProgress);
  if (response.status === 401 && (await refreshSession())) response = await sendWithProgress(path, form, onProgress);
  if (!response.ok) throw await errorFrom(response);
  if (response.status === 204) return undefined as T;
  const type = response.headers.get('content-type') ?? '';
  return (type.includes('json') ? await response.json() : await response.text()) as T;
}

export async function requestBlob(path: string, method = 'GET', options: RequestOptions = {}): Promise<Blob> {
  const response = await authorised(method, path, options);
  if (!response.ok) throw await errorFrom(response);
  return response.blob();
}

/**
 * ws(s):// URL for a path on the API. With `apiOrigin` (VITE_SAATHI_API_ORIGIN) it goes straight to the API, for hosts
 * whose /api proxy cannot carry WebSockets; otherwise it follows API_BASE whether that is relative or absolute.
 */
export function socketUrl(path: string, apiOrigin: string = config.apiOrigin): string {
  const base = new URL(apiOrigin || API_BASE, window.location.href);
  base.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${base.toString().replace(/\/$/, '')}${path}`;
}

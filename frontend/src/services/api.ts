export const API_BASE_URL: string =
  import.meta.env?.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

// The legacy workspace requires several APIs that do not yet exist.
export const USE_MOCK_DATA: boolean = true;
export function isLiveRegistry(params: URLSearchParams) {
  const defaultMode = import.meta.env?.VITE_USE_MOCK_DATA === 'false' ? 'live' : 'demo';
  return (params.get('mode') ?? defaultMode) === 'live';
}

export function isLiveWorkspace({ pathname, search }: { pathname: string; search: string }) {
  return /^\/assistant\/?$/.test(pathname) ||
    (/^\/experiments\/?$/.test(pathname) && isLiveRegistry(new URLSearchParams(search)));
}

const DEFAULT_TIMEOUT_MS = 15000;

export type AuthTokenProvider = () => Promise<string | null> | string | null;

let authTokenProvider: AuthTokenProvider | null = null;

/**
 * Registers an optional token provider for future FastAPI Bearer authentication
 * without coupling auth state to individual UI components.
 */
export function setAuthTokenProvider(provider: AuthTokenProvider | null): void {
  authTokenProvider = provider;
}

export interface ApiRequestOptions extends Omit<RequestInit, 'body' | 'method'> {
  timeoutMs?: number;
  body?: unknown;
}

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  readonly path: string;

  constructor(status: number, detail: string, path: string) {
    super(`API Error (${status}) at ${path}: ${detail}`);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    this.path = path;
  }
}

function formatFastApiDetail(detail: unknown): string {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (item && typeof item === 'object') {
          const entry = item as { loc?: unknown; msg?: unknown };
          const loc = Array.isArray(entry.loc) ? entry.loc.join('.') : '';
          const msg = typeof entry.msg === 'string' ? entry.msg : JSON.stringify(item);
          return loc ? `${loc}: ${msg}` : msg;
        }
        return String(item);
      })
      .join('; ');
  }
  if (detail && typeof detail === 'object') {
    return JSON.stringify(detail);
  }
  return String(detail);
}

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const contentType = response.headers.get('content-type') ?? '';
    const text = await response.text();
    if (!text.trim()) {
      return response.statusText || `HTTP ${response.status}`;
    }
    if (contentType.includes('application/json') || text.trim().startsWith('{') || text.trim().startsWith('[')) {
      try {
        const payload = JSON.parse(text) as { detail?: unknown; message?: unknown; error?: unknown };
        if (payload.detail !== undefined) return formatFastApiDetail(payload.detail);
        if (typeof payload.message === 'string') return payload.message;
        if (typeof payload.error === 'string') return payload.error;
        return JSON.stringify(payload);
      } catch {
        return text;
      }
    }
    return text;
  } catch {
    return response.statusText || 'Unknown network error';
  }
}

function isJsonSerializableBody(body: unknown): boolean {
  if (body === undefined || body === null) return false;
  if (typeof body === 'string') return false;
  if (typeof FormData !== 'undefined' && body instanceof FormData) return false;
  if (typeof Blob !== 'undefined' && body instanceof Blob) return false;
  if (typeof URLSearchParams !== 'undefined' && body instanceof URLSearchParams) return false;
  if (typeof ArrayBuffer !== 'undefined' && (body instanceof ArrayBuffer || ArrayBuffer.isView(body))) return false;
  return true;
}

async function request<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options: ApiRequestOptions = {}
): Promise<T> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, body, headers, signal, ...rest } = options;
  const controller = new AbortController();
  const timeoutId = globalThis.setTimeout(() => controller.abort(), timeoutMs);

  const forwardAbort = () => controller.abort();
  if (signal?.aborted) {
    controller.abort();
  } else {
    signal?.addEventListener('abort', forwardAbort, { once: true });
  }

  try {
    const token = authTokenProvider ? await authTokenProvider() : null;
    const normalizedPath = path.startsWith('/') ? path : `/${path}`;
    const url = `${API_BASE_URL.replace(/\/+$/, '')}${normalizedPath}`;

    const requestHeaders = new Headers(headers);
    const jsonBody = isJsonSerializableBody(body);
    if (!requestHeaders.has('Content-Type') && jsonBody) {
      requestHeaders.set('Content-Type', 'application/json');
    }
    if (token && !requestHeaders.has('Authorization')) {
      requestHeaders.set('Authorization', `Bearer ${token}`);
    }

    const serializedBody: BodyInit | undefined =
      body === undefined
        ? undefined
        : jsonBody
          ? JSON.stringify(body)
          : (body as BodyInit);

    const response = await fetch(url, {
      method,
      headers: requestHeaders,
      body: serializedBody,
      signal: controller.signal,
      ...rest,
    });

    if (!response.ok) {
      const detail = await parseErrorDetail(response);
      throw new ApiError(response.status, detail, normalizedPath);
    }

    if (response.status === 204 || response.status === 205) {
      return undefined as T;
    }

    const rawText = await response.text();
    if (!rawText.trim()) {
      return undefined as T;
    }

    const contentType = response.headers.get('content-type') ?? '';
    if (contentType.includes('application/json') || rawText.trim().startsWith('{') || rawText.trim().startsWith('[')) {
      try {
        return JSON.parse(rawText) as T;
      } catch {
        throw new ApiError(response.status, 'Server returned malformed JSON payload', normalizedPath);
      }
    }

    return rawText as unknown as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError(408, 'Request timed out or was cancelled', path);
    }
    throw new ApiError(0, err instanceof Error ? err.message : 'Network request failed', path);
  } finally {
    globalThis.clearTimeout(timeoutId);
    signal?.removeEventListener('abort', forwardAbort);
  }
}

export const apiClient = {
  get: <T>(path: string, options?: ApiRequestOptions) => request<T>('GET', path, options),
  post: <T>(path: string, body?: unknown, options?: ApiRequestOptions) =>
    request<T>('POST', path, { ...options, body }),
  put: <T>(path: string, body?: unknown, options?: ApiRequestOptions) =>
    request<T>('PUT', path, { ...options, body }),
  patch: <T>(path: string, body?: unknown, options?: ApiRequestOptions) =>
    request<T>('PATCH', path, { ...options, body }),
  delete: <T>(path: string, options?: ApiRequestOptions) => request<T>('DELETE', path, options),
};

/// <reference types="vite/client" />

export const DEFAULT_API_BASE_URL = '/api/v1';
export const DEFAULT_API_TIMEOUT_MS = 10_000;

export function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL;
  const value = typeof raw === 'string' ? raw.trim() : '';
  return value === '' ? DEFAULT_API_BASE_URL : value;
}

export function getApiTimeoutMs(): number {
  const raw = import.meta.env.VITE_API_TIMEOUT_MS;
  if (typeof raw !== 'string' || raw.trim() === '') {
    return DEFAULT_API_TIMEOUT_MS;
  }

  const value = Number(raw);
  return Number.isFinite(value) && value > 0 ? value : DEFAULT_API_TIMEOUT_MS;
}

import { getApiBaseUrl, getApiTimeoutMs } from '../config/env';
import { getAuthToken } from '../auth/tokenProvider';
import { clearSession } from '../../app/auth/session';
import { parseProblemResponse } from './problem';
import type { ApiError } from './types';

export interface ApiRequestOptions extends Omit<RequestInit, 'signal'> {
  /** 显式指定追踪 ID；缺省时自动生成。 */
  traceId?: string;
  /** 覆盖默认单请求超时毫秒数。 */
  timeoutMs?: number;
  /**
   * 跳过自动注入 `Authorization: Bearer`（例如健康检查或匿名请求）。
   * 若调用方已显式提供 `Authorization`，则不会被覆盖。
   */
  skipAuth?: boolean;
}

export interface ApiBlobResponse {
  data: Blob;
  headers: Headers;
  status: number;
}

/** 生成请求追踪 ID，`crypto.randomUUID` 不可用时降级。 */
export function createTraceId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `trace-${Date.now().toString(16)}-${Math.random().toString(16).slice(2, 10)}`;
}

/** 拼接 base URL 与路径，避免出现双斜杠。 */
export function joinApiUrl(baseUrl: string, path: string): string {
  const base = baseUrl.replace(/\/+$/, '');
  const suffix = path.replace(/^\/+/, '');
  if (suffix === '') {
    return base === '' ? '/' : base;
  }
  return `${base}/${suffix}`;
}

function timeoutError(traceId: string): ApiError {
  return {
    kind: 'timeout',
    status: 0,
    code: 'REQUEST_TIMEOUT',
    title: '请求超时',
    traceId,
  };
}

function networkError(traceId: string, cause: unknown): ApiError {
  return {
    kind: 'network',
    status: 0,
    code: 'NETWORK_ERROR',
    title: '网络请求失败',
    traceId,
    cause,
  };
}

function invalidResponseError(status: number, traceId: string, cause?: unknown): ApiError {
  return {
    kind: 'invalid-response',
    status,
    code: 'INVALID_RESPONSE',
    title: '响应无法解析',
    traceId,
    cause,
  };
}

/**
 * 统一的 typed API 请求入口。
 *
 * - 自动拼接 base URL、生成 `X-Trace-Id`、设置默认 `Accept`。
 * - 通过 `AbortController` 实现超时。
 * - 非 2xx 响应解析 `application/problem+json` 并抛出 `ApiError`。
 */
export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const {
    traceId: explicitTraceId,
    timeoutMs,
    skipAuth = false,
    headers,
    ...rest
  } = options;

  const requestHeaders = new Headers(headers);
  const headerTraceId = requestHeaders.get('X-Trace-Id')?.trim() || undefined;
  const requestTraceId = explicitTraceId?.trim() || headerTraceId || createTraceId();
  requestHeaders.set('X-Trace-Id', requestTraceId);

  if (!requestHeaders.has('Accept')) {
    requestHeaders.set('Accept', 'application/json');
  }

  if (!skipAuth && !requestHeaders.has('Authorization')) {
    const token = getAuthToken();
    if (token) {
      requestHeaders.set('Authorization', `Bearer ${token}`);
    }
  }

  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(
    () => {
      timedOut = true;
      controller.abort();
    },
    timeoutMs ?? getApiTimeoutMs(),
  );

  try {
    let response: Response;
    try {
      response = await fetch(joinApiUrl(getApiBaseUrl(), path), {
        ...rest,
        headers: requestHeaders,
        signal: controller.signal,
      });
    } catch (cause) {
      if (timedOut) {
        throw timeoutError(requestTraceId);
      }
      throw networkError(requestTraceId, cause);
    }

    if (!response.ok) {
      const apiError = await parseProblemResponse(response, requestTraceId);
      if (response.status === 401) {
        // 令牌缺失、过期或无效：清理 OIDC 会话；导航由上层统一处理。
        clearSession();
      }
      if (timedOut) {
        throw timeoutError(requestTraceId);
      }
      throw apiError;
    }

    if (response.status === 204) {
      return undefined as unknown as T;
    }

    let text: string;
    try {
      text = await response.text();
    } catch (cause) {
      if (timedOut) {
        throw timeoutError(requestTraceId);
      }
      throw networkError(requestTraceId, cause);
    }

    if (text.trim() === '') {
      return undefined as unknown as T;
    }

    try {
      return JSON.parse(text) as T;
    } catch (cause) {
      throw invalidResponseError(response.status, requestTraceId, cause);
    }
  } finally {
    clearTimeout(timer);
  }
}

/**
 * 与 `apiRequest` 共用鉴权、追踪、超时和 Problem Details，但保留二进制响应。
 * 用于审计 CSV 等需要读取响应头和 Blob 的受保护下载。
 */
export async function apiBlobRequest(
  path: string,
  options: ApiRequestOptions = {},
): Promise<ApiBlobResponse> {
  const {
    traceId: explicitTraceId,
    timeoutMs,
    skipAuth = false,
    headers,
    ...rest
  } = options;

  const requestHeaders = new Headers(headers);
  const headerTraceId = requestHeaders.get('X-Trace-Id')?.trim() || undefined;
  const requestTraceId = explicitTraceId?.trim() || headerTraceId || createTraceId();
  requestHeaders.set('X-Trace-Id', requestTraceId);

  if (!requestHeaders.has('Accept')) {
    requestHeaders.set('Accept', 'application/json');
  }

  if (!skipAuth && !requestHeaders.has('Authorization')) {
    const token = getAuthToken();
    if (token) {
      requestHeaders.set('Authorization', `Bearer ${token}`);
    }
  }

  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(
    () => {
      timedOut = true;
      controller.abort();
    },
    timeoutMs ?? getApiTimeoutMs(),
  );

  try {
    let response: Response;
    try {
      response = await fetch(joinApiUrl(getApiBaseUrl(), path), {
        ...rest,
        headers: requestHeaders,
        signal: controller.signal,
      });
    } catch (cause) {
      if (timedOut) {
        throw timeoutError(requestTraceId);
      }
      throw networkError(requestTraceId, cause);
    }

    if (!response.ok) {
      const apiError = await parseProblemResponse(response, requestTraceId);
      if (response.status === 401) {
        clearSession();
      }
      throw apiError;
    }

    try {
      return {
        data: await response.blob(),
        headers: response.headers,
        status: response.status,
      };
    } catch (cause) {
      if (timedOut) {
        throw timeoutError(requestTraceId);
      }
      throw networkError(requestTraceId, cause);
    }
  } finally {
    clearTimeout(timer);
  }
}

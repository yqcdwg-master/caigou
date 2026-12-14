import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiBlobRequest, apiRequest, createTraceId, joinApiUrl } from './client';
import {
  clearTokenUser,
  getAuthToken,
  setTokenUser,
} from '../auth/tokenProvider';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function problemResponse(
  body: Record<string, unknown>,
  status: number,
  headers: Record<string, string> = {},
): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/problem+json', ...headers },
  });
}

const notFoundProblem = {
  type: 'about:blank',
  title: 'Not Found',
  status: 404,
  code: 'RESOURCE_NOT_FOUND',
  detail: '资源不存在',
  instance: '/api/v1/not-exist',
  traceId: 'body-trace',
};

const notReadyProblem = {
  type: 'about:blank',
  title: 'Service Unavailable',
  status: 503,
  code: 'NOT_READY',
  detail: '数据库未就绪',
  traceId: 'ready-trace',
};

beforeEach(() => {
  clearTokenUser();
  window.sessionStorage.clear();
  window.localStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.useRealTimers();
  vi.restoreAllMocks();
  clearTokenUser();
  window.sessionStorage.clear();
  window.localStorage.clear();
});

describe('joinApiUrl', () => {
  it('拼接 base URL 与路径且不产生双斜杠', () => {
    expect(joinApiUrl('/api/v1', '/health/live')).toBe('/api/v1/health/live');
    expect(joinApiUrl('/api/v1/', '/health/live')).toBe('/api/v1/health/live');
    expect(joinApiUrl('/api/v1', 'health/live')).toBe('/api/v1/health/live');
  });
});

describe('createTraceId', () => {
  it('生成非空追踪 ID', () => {
    expect(createTraceId()).toBeTruthy();
  });
});

describe('apiRequest', () => {
  it('拼接 URL、生成 X-Trace-Id 并返回 JSON', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ status: 'ok' }));
    vi.stubGlobal('fetch', fetchMock);

    const data = await apiRequest<{ status: string }>('/health/live');

    expect(data).toEqual({ status: 'ok' });
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/health/live');
    const headers = init.headers as Headers;
    expect(headers.get('X-Trace-Id')).toBeTruthy();
    expect(headers.get('Accept')).toBe('application/json');
  });

  it('调用方显式 traceId 优先', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/demo', { traceId: 'explicit-trace' });

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect((init.headers as Headers).get('X-Trace-Id')).toBe('explicit-trace');
  });

  it('请求头 traceId 为空字符串时生成并写入非空值', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/demo', { headers: { 'X-Trace-Id': '' } });

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect((init.headers as Headers).get('X-Trace-Id')).toBeTruthy();
  });

  it('仅通过请求头传入 X-Trace-Id 时，网络错误回退使用该值', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));

    await expect(
      apiRequest('/demo', { headers: { 'X-Trace-Id': 'header-trace' } }),
    ).rejects.toMatchObject({
      kind: 'network',
      status: 0,
      code: 'NETWORK_ERROR',
      traceId: 'header-trace',
    });
  });

  it('204 响应返回 undefined', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })));

    await expect(apiRequest<void>('/demo')).resolves.toBeUndefined();
  });

  it('2xx 空响应体返回 undefined', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 200 })));

    await expect(apiRequest<void>('/demo')).resolves.toBeUndefined();
  });

  it('2xx 非 JSON 映射 INVALID_RESPONSE', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('<html>', { status: 200 })),
    );

    await expect(apiRequest('/demo')).rejects.toMatchObject({
      kind: 'invalid-response',
      status: 200,
      code: 'INVALID_RESPONSE',
    });
  });

  it('404 problem 映射 code、status、detail 和 traceId', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(problemResponse(notFoundProblem, 404)));

    await expect(apiRequest('/not-exist')).rejects.toMatchObject({
      kind: 'problem',
      status: 404,
      code: 'RESOURCE_NOT_FOUND',
      title: 'Not Found',
      detail: '资源不存在',
      instance: '/api/v1/not-exist',
      traceId: 'body-trace',
    });
  });

  it('503 NOT_READY problem 映射正确', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(problemResponse(notReadyProblem, 503)));

    await expect(apiRequest('/health/ready')).rejects.toMatchObject({
      kind: 'problem',
      status: 503,
      code: 'NOT_READY',
      traceId: 'ready-trace',
    });
  });

  it('problem 响应体 traceId 优先于响应头', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(problemResponse(notFoundProblem, 404, { 'X-Trace-Id': 'header-trace' })),
    );

    await expect(apiRequest('/not-exist')).rejects.toMatchObject({ traceId: 'body-trace' });
  });

  it('problem 响应体缺少 traceId 时回填响应头', async () => {
    const withoutTraceId = { ...notFoundProblem, traceId: undefined };
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(problemResponse(withoutTraceId, 404, { 'X-Trace-Id': 'header-trace' })),
    );

    await expect(apiRequest('/not-exist')).rejects.toMatchObject({ traceId: 'header-trace' });
  });

  it('非 JSON 错误响应映射 INVALID_RESPONSE', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('<html>oops</html>', { status: 502 })),
    );

    await expect(apiRequest('/demo')).rejects.toMatchObject({
      kind: 'invalid-response',
      status: 502,
      code: 'INVALID_RESPONSE',
    });
  });

  it('无响应体的非 2xx 映射 UNKNOWN_ERROR', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 500 })));

    await expect(apiRequest('/demo')).rejects.toMatchObject({
      kind: 'invalid-response',
      status: 500,
      code: 'UNKNOWN_ERROR',
    });
  });

  it('网络失败映射 NETWORK_ERROR', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));

    await expect(apiRequest('/demo')).rejects.toMatchObject({
      kind: 'network',
      status: 0,
      code: 'NETWORK_ERROR',
    });
  });

  it('超时映射 REQUEST_TIMEOUT', async () => {
    vi.useFakeTimers();
    const fetchMock = vi.fn(
      (_url: string, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => {
            reject(new DOMException('Aborted', 'AbortError'));
          });
        }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const request = apiRequest('/slow', { timeoutMs: 1000 });
    const assertion = expect(request).rejects.toMatchObject({
      kind: 'timeout',
      status: 0,
      code: 'REQUEST_TIMEOUT',
    });

    await vi.advanceTimersByTimeAsync(1000);
    await assertion;
  });
});

describe('apiRequest auth', () => {
  function getHeaders(fetchMock: ReturnType<typeof vi.fn>): Headers {
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    return init.headers as Headers;
  }

  it('自动注入 Bearer id_token', async () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/me');

    expect(getHeaders(fetchMock).get('Authorization')).toBe('Bearer id-token-value');
  });

  it('access token 模式下注入 access_token', async () => {
    vi.stubEnv('VITE_OIDC_TOKEN_KIND', 'access_token');
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/me');

    expect(getHeaders(fetchMock).get('Authorization')).toBe('Bearer access-token-value');
  });

  it('无令牌时不注入 Authorization', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/me');

    expect(getHeaders(fetchMock).has('Authorization')).toBe(false);
  });

  it('skipAuth 显式跳过注入', async () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/health/live', { skipAuth: true });

    expect(getHeaders(fetchMock).has('Authorization')).toBe(false);
  });

  it('显式 Authorization 不被覆盖', async () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiRequest('/me', { headers: { Authorization: 'Bearer custom' } });

    expect(getHeaders(fetchMock).get('Authorization')).toBe('Bearer custom');
  });

  it('401 清理 OIDC 会话和内存令牌', async () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    window.sessionStorage.setItem('oidc.user:http://localhost:5556/dex:caigou-web', 'stored');
    const fetchMock = vi.fn().mockResolvedValue(
      problemResponse(
        {
          type: 'about:blank',
          title: 'Unauthorized',
          status: 401,
          code: 'TOKEN_EXPIRED',
          traceId: 'auth-trace',
        },
        401,
      ),
    );
    vi.stubGlobal('fetch', fetchMock);

    await expect(apiRequest('/me')).rejects.toMatchObject({
      kind: 'problem',
      status: 401,
      code: 'TOKEN_EXPIRED',
    });

    expect(getAuthToken()).toBeUndefined();
    expect(
      window.sessionStorage.getItem('oidc.user:http://localhost:5556/dex:caigou-web'),
    ).toBeNull();
  });

  it('403 不清理会话', async () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    window.sessionStorage.setItem('oidc.user:http://localhost:5556/dex:caigou-web', 'stored');
    const fetchMock = vi.fn().mockResolvedValue(
      problemResponse(
        {
          type: 'about:blank',
          title: 'Forbidden',
          status: 403,
          code: 'ACCESS_DENIED',
          traceId: 'forbidden-trace',
        },
        403,
      ),
    );
    vi.stubGlobal('fetch', fetchMock);

    await expect(apiRequest('/iam/users')).rejects.toMatchObject({
      status: 403,
      code: 'ACCESS_DENIED',
    });

    expect(getAuthToken()).toBe('id-token-value');
    expect(
      window.sessionStorage.getItem('oidc.user:http://localhost:5556/dex:caigou-web'),
    ).toBe('stored');
  });
});

describe('apiBlobRequest', () => {
  it('保留二进制响应、状态和响应头', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(new Blob(['a,b'], { type: 'text/csv' }), {
          status: 200,
          headers: {
            'Content-Type': 'text/csv',
            'Content-Disposition': 'attachment; filename="audit.csv"',
          },
        }),
      ),
    );

    const response = await apiBlobRequest('/audit-events/export', {
      headers: { Accept: 'text/csv' },
    });

    expect(response.status).toBe(200);
    expect(response.data.type).toBe('text/csv');
    expect(response.data.size).toBeGreaterThan(0);
    expect(response.headers.get('Content-Disposition')).toBe(
      'attachment; filename="audit.csv"',
    );
  });

  it('401 problem 清理 OIDC 会话和内存令牌', async () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    window.sessionStorage.setItem('oidc.user:http://localhost:5556/dex:caigou-web', 'stored');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        problemResponse(
          {
            type: 'about:blank',
            title: 'Unauthorized',
            status: 401,
            code: 'TOKEN_EXPIRED',
            traceId: 'blob-auth-trace',
          },
          401,
        ),
      ),
    );

    await expect(apiBlobRequest('/audit-events/export')).rejects.toMatchObject({
      kind: 'problem',
      status: 401,
      code: 'TOKEN_EXPIRED',
      traceId: 'blob-auth-trace',
    });

    expect(getAuthToken()).toBeUndefined();
    expect(
      window.sessionStorage.getItem('oidc.user:http://localhost:5556/dex:caigou-web'),
    ).toBeNull();
  });
});

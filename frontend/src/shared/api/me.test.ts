import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { server } from '../../test/mocks/server';
import { getMe } from './me';

beforeAll(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:5173/api/v1');
  server.listen({ onUnhandledRequest: 'error' });
  const interceptedFetch = globalThis.fetch;
  vi.stubGlobal('fetch', (input: RequestInfo | URL, init?: RequestInit) =>
    interceptedFetch(input, init ? { ...init, signal: undefined } : init),
  );
});

afterEach(() => {
  server.resetHandlers();
});

afterAll(() => {
  server.close();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('getMe', () => {
  it('返回类型化的当前用户与 allowedActions', async () => {
    const me = await getMe();

    expect(me.user.subject).toBe('dev-admin');
    expect(me.user.displayName).toBe('管理员');
    expect(me.organizations[0]?.code).toBe('ORG-HQ');
    expect(me.allowedActions).toContain('iam_user:manage');
    expect(me.allowedActions).toContain('iam_user:read');
  });

  it('403 USER_DISABLED 映射为 problem ApiError', async () => {
    server.use(
      http.get(/\/api\/v1\/me$/, () =>
        HttpResponse.json(
          {
            type: 'about:blank',
            title: '用户已停用',
            status: 403,
            code: 'USER_DISABLED',
            detail: '当前账号不可用，请联系管理员。',
            traceId: 'disabled-trace',
          },
          {
            status: 403,
            headers: {
              'Content-Type': 'application/problem+json',
              'X-Trace-Id': 'header-trace',
            },
          },
        ),
      ),
    );

    await expect(getMe()).rejects.toMatchObject({
      kind: 'problem',
      status: 403,
      code: 'USER_DISABLED',
      traceId: 'disabled-trace',
    });
  });
});

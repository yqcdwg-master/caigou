import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { iamUserDetailFixture, iamUserListFixture } from '../../test/fixtures/iamUsers';
import { server } from '../../test/mocks/server';
import { getIamUser, listIamUsers } from './iamUsers';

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

describe('listIamUsers', () => {
  it('按白名单参数构造查询，且不发送 orgId/deptId', async () => {
    let captured: URL | undefined;
    server.use(
      http.get(/\/api\/v1\/iam\/users$/, ({ request }) => {
        captured = new URL(request.url);
        return HttpResponse.json(iamUserListFixture);
      }),
    );

    const result = await listIamUsers({
      page: 2,
      size: 10,
      status: 'ACTIVE',
      q: ' 王 ',
      sort: 'email,desc',
    });

    expect(captured?.searchParams.get('page')).toBe('2');
    expect(captured?.searchParams.get('size')).toBe('10');
    expect(captured?.searchParams.get('status')).toBe('ACTIVE');
    expect(captured?.searchParams.get('q')).toBe('王');
    expect(captured?.searchParams.get('sort')).toBe('email,desc');
    expect(captured?.searchParams.has('orgId')).toBe(false);
    expect(captured?.searchParams.has('deptId')).toBe(false);
    expect(result.data[0]?.displayName).toBe('王采购');
  });

  it('缺省时使用默认排序', async () => {
    let captured: URL | undefined;
    server.use(
      http.get(/\/api\/v1\/iam\/users$/, ({ request }) => {
        captured = new URL(request.url);
        return HttpResponse.json(iamUserListFixture);
      }),
    );

    await listIamUsers();

    expect(captured?.searchParams.get('sort')).toBe('displayName,asc');
    expect(captured?.searchParams.has('q')).toBe(false);
  });

  it('403 ACCESS_DENIED 映射为 problem ApiError', async () => {
    server.use(
      http.get(/\/api\/v1\/iam\/users$/, () =>
        HttpResponse.json(
          {
            type: 'about:blank',
            title: '缺少访问权限',
            status: 403,
            code: 'ACCESS_DENIED',
            detail: '当前账号无权访问 IAM 用户目录。',
            traceId: 'forbidden-trace',
          },
          {
            status: 403,
            headers: { 'Content-Type': 'application/problem+json' },
          },
        ),
      ),
    );

    await expect(listIamUsers()).rejects.toMatchObject({
      kind: 'problem',
      status: 403,
      code: 'ACCESS_DENIED',
      traceId: 'forbidden-trace',
    });
  });
});

describe('getIamUser', () => {
  it('按 id 请求详情并返回授权关系', async () => {
    let capturedPath: string | undefined;
    server.use(
      http.get(/\/api\/v1\/iam\/users\/[^/]+$/, ({ request }) => {
        capturedPath = new URL(request.url).pathname;
        return HttpResponse.json(iamUserDetailFixture);
      }),
    );

    const detail = await getIamUser(iamUserDetailFixture.id);

    expect(capturedPath).toBe(`/api/v1/iam/users/${iamUserDetailFixture.id}`);
    expect(detail.subject).toBe('dev-buyer');
    expect(detail.assignments[0]?.roleCode).toBe('BUYER');
    expect(detail.assignments[0]?.scopeType).toBe('ORG');
  });
});

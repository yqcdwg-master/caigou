import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { categoryActiveFixture } from '../../test/fixtures/baseData';
import { server } from '../../test/mocks/server';
import {
  buildBaseDataListQuery,
  changeBaseDataStatus,
  updateBaseData,
} from './baseData';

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

describe('buildBaseDataListQuery', () => {
  it('默认只查启用项并按编码升序，不携带组织参数', () => {
    const query = buildBaseDataListQuery('categories', { status: 'ACTIVE' });
    const search = new URLSearchParams(query.split('?')[1]);

    expect(query.startsWith('/base-data/categories?')).toBe(true);
    expect(search.get('status')).toBe('ACTIVE');
    expect(search.get('sort')).toBe('code,asc');
    expect(search.has('orgId')).toBe(false);
    expect(search.has('deptId')).toBe(false);
  });

  it('维护页可显式切换为 ALL', () => {
    const search = new URLSearchParams(
      buildBaseDataListQuery('uoms', { status: 'ALL' }).split('?')[1],
    );
    expect(search.get('status')).toBe('ALL');
  });
});

describe('updateBaseData', () => {
  it('发送 If-Match 版本号，且编辑体不包含编码与组织', async () => {
    let header: string | null = null;
    let body: unknown;
    server.use(
      http.put(/\/api\/v1\/base-data\/[^/]+\/[^/]+$/, async ({ request }) => {
        header = request.headers.get('If-Match');
        body = await request.json();
        return HttpResponse.json({ ...categoryActiveFixture, version: 2 });
      }),
    );

    const updated = await updateBaseData(
      'categories',
      categoryActiveFixture.id,
      { name: 'IT 硬件（新）', goodsOrService: 'GOODS' },
      1,
    );

    expect(header).toBe('"1"');
    expect(body).toEqual({ name: 'IT 硬件（新）', goodsOrService: 'GOODS' });
    expect(updated.version).toBe(2);
  });
});

describe('changeBaseDataStatus', () => {
  it('状态动作携带 If-Match 并返回新版本', async () => {
    let path: string | undefined;
    let header: string | null = null;
    server.use(
      http.post(
        /\/api\/v1\/base-data\/[^/]+\/[^/]+\/actions\/(?:activate|deactivate)$/,
        ({ request }) => {
          path = new URL(request.url).pathname;
          header = request.headers.get('If-Match');
          return HttpResponse.json({ ...categoryActiveFixture, status: 'INACTIVE', version: 2 });
        },
      ),
    );

    const updated = await changeBaseDataStatus(
      'categories',
      categoryActiveFixture.id,
      'deactivate',
      1,
    );

    expect(path).toBe(`/api/v1/base-data/categories/${categoryActiveFixture.id}/actions/deactivate`);
    expect(header).toBe('"1"');
    expect(updated.status).toBe('INACTIVE');
  });
});

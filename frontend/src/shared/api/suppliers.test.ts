import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import {
  supplierImportResultFixture,
  supplierListFixture,
} from '../../test/fixtures/suppliers';
import { server } from '../../test/mocks/server';
import {
  buildSupplierListQuery,
  importSuppliers,
  listSuppliers,
  parseInvalidRows,
} from './suppliers';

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

describe('buildSupplierListQuery', () => {
  it('仅发送白名单参数，不包含组织/部门范围', () => {
    const query = buildSupplierListQuery({
      page: 1,
      size: 50,
      keyword: '  华东  ',
      status: 'INACTIVE',
      sort: 'syncedAt,desc',
    });
    const search = new URLSearchParams(query.split('?')[1]);

    expect(search.get('page')).toBe('1');
    expect(search.get('size')).toBe('50');
    expect(search.get('keyword')).toBe('华东');
    expect(search.get('status')).toBe('INACTIVE');
    expect(search.get('sort')).toBe('syncedAt,desc');
    expect(search.has('orgId')).toBe(false);
    expect(search.has('deptId')).toBe(false);
  });

  it('缺省使用名称升序', () => {
    expect(buildSupplierListQuery()).toBe('/suppliers?sort=name%2Casc');
  });
});

describe('listSuppliers', () => {
  it('返回列表响应', async () => {
    let captured: URL | undefined;
    server.use(
      http.get(/\/api\/v1\/suppliers(?:\?.*)?$/, ({ request }) => {
        captured = new URL(request.url);
        return HttpResponse.json(supplierListFixture);
      }),
    );

    const result = await listSuppliers({ status: 'BLACKLISTED' });

    expect(captured?.searchParams.get('status')).toBe('BLACKLISTED');
    expect(result.data).toHaveLength(3);
    expect(result.data[2]?.status).toBe('BLACKLISTED');
  });
});

describe('importSuppliers', () => {
  it('提交 syncedAt 与 suppliers 并返回计数', async () => {
    let body: unknown;
    server.use(
      http.post(/\/api\/v1\/suppliers\/import$/, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(supplierImportResultFixture);
      }),
    );

    const result = await importSuppliers({
      syncedAt: '2026-12-12T10:30:00+08:00',
      suppliers: [
        { externalId: 'EXT-0001', code: 'SUP-0001', name: '示例', status: 'ACTIVE' },
      ],
    });

    expect(body).toEqual({
      syncedAt: '2026-12-12T10:30:00+08:00',
      suppliers: [
        { externalId: 'EXT-0001', code: 'SUP-0001', name: '示例', status: 'ACTIVE' },
      ],
    });
    expect(result).toMatchObject({ imported: 2, updated: 1, skippedStale: 0 });
  });
});

describe('parseInvalidRows', () => {
  it('提取行号、外部 ID、字段与原因', () => {
    const rows = parseInvalidRows({
      invalidRows: [
        {
          index: 2,
          externalId: null,
          errors: [{ field: 'externalId', code: 'REQUIRED', message: 'externalId 不能为空' }],
        },
        {
          index: 5,
          externalId: 'EXT-0006',
          errors: [
            {
              field: 'status',
              code: 'INVALID_ENUM',
              message: 'status 必须是 ACTIVE、INACTIVE 或 BLACKLISTED',
            },
          ],
        },
        { index: 'bad', errors: [] },
      ],
    });

    expect(rows).toHaveLength(2);
    expect(rows[0]).toMatchObject({ index: 2, externalId: null });
    expect(rows[1]?.errors[0]?.field).toBe('status');
  });

  it('details 缺失或格式非法时返回空数组', () => {
    expect(parseInvalidRows(undefined)).toEqual([]);
    expect(parseInvalidRows({ invalidRows: 'x' })).toEqual([]);
  });
});

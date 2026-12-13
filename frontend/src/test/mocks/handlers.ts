import { http, HttpResponse } from 'msw';
import { baseDataFixtures } from '../fixtures/baseData';
import { fxRateFixture, fxRateListFixture } from '../fixtures/fxRates';
import { healthLiveFixture, healthReadyFixture } from '../fixtures/health';
import { iamUserDetailFixture, iamUserListFixture } from '../fixtures/iamUsers';
import { meFixture } from '../fixtures/me';
import {
  supplierBlacklistedDetailFixture,
  supplierDetailFixture,
  supplierImportResultFixture,
  supplierListFixture,
} from '../fixtures/suppliers';

const NOW = '2026-12-12T12:00:00+08:00';

function problem(
  status: number,
  code: string,
  title: string,
  detail?: string,
): Response {
  return HttpResponse.json(
    {
      type: 'about:blank',
      title,
      status,
      code,
      detail,
      traceId: `mock-${code.toLowerCase()}`,
    },
    {
      status,
      headers: {
        'Content-Type': 'application/problem+json',
        'X-Trace-Id': `mock-${code.toLowerCase()}`,
      },
    },
  );
}

type BaseDataType = keyof typeof baseDataFixtures;

function isBaseDataType(value: string): value is BaseDataType {
  return value in baseDataFixtures;
}

function allBaseData(type: BaseDataType) {
  return [...baseDataFixtures[type]];
}

function findBaseData(type: BaseDataType, id: string) {
  return allBaseData(type).find((record) => record.id === id);
}

export const handlers = [
  http.get(/\/api\/v1\/health\/live$/, () =>
    HttpResponse.json(healthLiveFixture, {
      headers: { 'X-Trace-Id': 'live-trace' },
    }),
  ),
  http.get(/\/api\/v1\/health\/ready$/, () =>
    HttpResponse.json(healthReadyFixture, {
      headers: { 'X-Trace-Id': 'ready-trace-header' },
    }),
  ),
  http.get(/\/api\/v1\/me$/, () =>
    HttpResponse.json(meFixture, {
      headers: { 'X-Trace-Id': 'me-trace' },
    }),
  ),
  http.get(/\/api\/v1\/iam\/users$/, () =>
    HttpResponse.json(iamUserListFixture, {
      headers: { 'X-Trace-Id': 'iam-users-trace' },
    }),
  ),
  http.get(/\/api\/v1\/iam\/users\/[^/]+$/, () =>
    HttpResponse.json(iamUserDetailFixture, {
      headers: { 'X-Trace-Id': 'iam-user-trace' },
    }),
  ),

  // 供应商
  http.post(/\/api\/v1\/suppliers\/import$/, () =>
    HttpResponse.json(supplierImportResultFixture, {
      headers: { 'X-Trace-Id': 'supplier-import-trace' },
    }),
  ),
  http.get(/\/api\/v1\/suppliers\/[^/?]+(?:\?.*)?$/, ({ request }) => {
    const url = new URL(request.url);
    const id = url.pathname.split('/').pop();
    if (id === supplierBlacklistedDetailFixture.id) {
      return HttpResponse.json(supplierBlacklistedDetailFixture, {
        headers: { 'X-Trace-Id': 'supplier-detail-trace', ETag: '"2"' },
      });
    }
    if (id === supplierDetailFixture.id) {
      return HttpResponse.json(supplierDetailFixture, {
        headers: { 'X-Trace-Id': 'supplier-detail-trace', ETag: '"3"' },
      });
    }
    return problem(404, 'RESOURCE_NOT_FOUND', '资源不存在', '未找到指定资源。');
  }),
  http.get(/\/api\/v1\/suppliers(?:\?.*)?$/, () =>
    HttpResponse.json(supplierListFixture, {
      headers: { 'X-Trace-Id': 'suppliers-trace' },
    }),
  ),

  // 基础数据：详情先于列表匹配
  http.get(/\/api\/v1\/base-data\/[^/?]+\/[^/?]+$/, ({ request }) => {
    const url = new URL(request.url);
    const segments = url.pathname.split('/');
    const type = segments[segments.length - 2];
    const id = segments[segments.length - 1];
    if (!isBaseDataType(type)) {
      return problem(404, 'RESOURCE_NOT_FOUND', '资源不存在', '未找到指定资源。');
    }
    const record = findBaseData(type, id);
    if (!record) {
      return problem(404, 'RESOURCE_NOT_FOUND', '资源不存在', '未找到指定资源。');
    }
    return HttpResponse.json(record, {
      headers: { 'X-Trace-Id': 'base-data-detail-trace', ETag: `"${record.version}"` },
    });
  }),
  http.post(
    /\/api\/v1\/base-data\/[^/?]+\/[^/?]+\/actions\/(?:activate|deactivate)$/,
    async ({ request }) => {
      const url = new URL(request.url);
      const segments = url.pathname.split('/');
      const type = segments[segments.length - 4];
      const id = segments[segments.length - 3];
      const action = segments[segments.length - 1];
      if (!isBaseDataType(type)) {
        return problem(404, 'RESOURCE_NOT_FOUND', '资源不存在', '未找到指定资源。');
      }
      const record = findBaseData(type, id);
      if (!record) {
        return problem(404, 'RESOURCE_NOT_FOUND', '资源不存在', '未找到指定资源。');
      }
      const updated = {
        ...record,
        status: action === 'activate' ? 'ACTIVE' : 'INACTIVE',
        version: record.version + 1,
        updatedAt: NOW,
      };
      return HttpResponse.json(updated, {
        headers: { 'X-Trace-Id': 'base-data-action-trace', ETag: `"${updated.version}"` },
      });
    },
  ),
  http.put(/\/api\/v1\/base-data\/[^/?]+\/[^/?]+$/, async ({ request }) => {
    const url = new URL(request.url);
    const segments = url.pathname.split('/');
    const type = segments[segments.length - 2];
    const id = segments[segments.length - 1];
    if (!isBaseDataType(type)) {
      return problem(404, 'RESOURCE_NOT_FOUND', '资源不存在', '未找到指定资源。');
    }
    const record = findBaseData(type, id);
    if (!record) {
      return problem(404, 'RESOURCE_NOT_FOUND', '资源不存在', '未找到指定资源。');
    }
    const body = (await request.json()) as Record<string, unknown>;
    const updated = {
      ...record,
      ...body,
      id: record.id,
      version: record.version + 1,
      updatedAt: NOW,
    };
    return HttpResponse.json(updated, {
      headers: { 'X-Trace-Id': 'base-data-update-trace', ETag: `"${updated.version}"` },
    });
  }),
  http.post(/\/api\/v1\/base-data\/[^/?]+$/, async ({ request }) => {
    const url = new URL(request.url);
    const type = url.pathname.split('/').pop() ?? '';
    if (!isBaseDataType(type)) {
      return problem(404, 'RESOURCE_NOT_FOUND', '资源不存在', '未找到指定资源。');
    }
    const body = (await request.json()) as Record<string, unknown>;
    const created = {
      id: 'ffffffff-ffff-4fff-8fff-ffffffffffff',
      ...body,
      status: 'ACTIVE',
      version: 1,
      createdAt: NOW,
      updatedAt: NOW,
    };
    return HttpResponse.json(created, {
      status: 201,
      headers: {
        'X-Trace-Id': 'base-data-create-trace',
        ETag: '"1"',
        Location: `/api/v1/base-data/${type}/${created.id}`,
      },
    });
  }),
  http.get(/\/api\/v1\/base-data\/[^/?]+(?:\?.*)?$/, ({ request }) => {
    const url = new URL(request.url);
    const type = url.pathname.split('/').pop() ?? '';
    if (!isBaseDataType(type)) {
      return problem(404, 'RESOURCE_NOT_FOUND', '资源不存在', '未找到指定资源。');
    }
    const status = url.searchParams.get('status') ?? 'ACTIVE';
    const data = allBaseData(type).filter((record) =>
      status === 'ALL' ? true : record.status === status,
    );
    return HttpResponse.json({
      data,
      page: { number: 0, size: 20, totalElements: data.length, totalPages: 1 },
    });
  }),

  // 手工汇率
  http.post(/\/api\/v1\/fx-rates$/, async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>;
    const created = {
      id: 'e2222222-2222-4222-8222-222222222222',
      ...body,
      attachmentId: null,
      version: 1,
      createdAt: NOW,
    };
    return HttpResponse.json(created, {
      status: 201,
      headers: { 'X-Trace-Id': 'fx-rate-create-trace' },
    });
  }),
  http.get(/\/api\/v1\/fx-rates\/[^/?]+(?:\?.*)?$/, () =>
    HttpResponse.json(fxRateFixture, {
      headers: { 'X-Trace-Id': 'fx-rate-detail-trace', ETag: '"1"' },
    }),
  ),
  http.get(/\/api\/v1\/fx-rates(?:\?.*)?$/, () =>
    HttpResponse.json(fxRateListFixture, {
      headers: { 'X-Trace-Id': 'fx-rates-trace' },
    }),
  ),
];

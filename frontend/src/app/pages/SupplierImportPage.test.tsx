import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { MemoryRouter } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { meFixture } from '../../test/fixtures/me';
import {
  supplierImportDraft,
  supplierImportResultFixture,
} from '../../test/fixtures/suppliers';
import { server } from '../../test/mocks/server';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { SupplierImportPage } from './SupplierImportPage';

vi.mock('../auth/AuthProvider', () => import('../../test/mocks/oidc'));

beforeAll(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:5173/api/v1');
  server.listen({ onUnhandledRequest: 'error' });
  const interceptedFetch = globalThis.fetch;
  vi.stubGlobal('fetch', (input: RequestInfo | URL, init?: RequestInit) =>
    interceptedFetch(input, init ? { ...init, signal: undefined } : init),
  );
});

beforeEach(() => {
  resetMockSession();
  setMockSession({
    isAuthenticated: true,
    principal: meFixture,
    allowedActions: ['supplier:read', 'supplier:import'],
  });
});

afterEach(() => {
  server.resetHandlers();
});

afterAll(() => {
  server.close();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <SupplierImportPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function pasteAndSubmit(json: string): Promise<void> {
  const user = userEvent.setup();
  const textarea = screen.getByLabelText('粘贴 JSON');
  await user.click(textarea);
  await user.paste(json);
  await user.click(screen.getByRole('button', { name: /开始导入/ }));
}

describe('SupplierImportPage', () => {
  it('成功导入展示批次、计数与警告', async () => {
    let body: unknown;
    server.use(
      http.post(/\/api\/v1\/suppliers\/import$/, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(supplierImportResultFixture);
      }),
    );

    renderPage();
    await pasteAndSubmit(JSON.stringify(supplierImportDraft));

    expect(await screen.findByText('导入完成')).toBeInTheDocument();
    expect(screen.getByText(supplierImportResultFixture.batchId)).toBeInTheDocument();
    expect(
      screen.getByText('第 3 行（EXT-0003）：供应商无主联系人'),
    ).toBeInTheDocument();
    expect(body).toMatchObject({ syncedAt: supplierImportDraft.syncedAt });
    expect((body as { suppliers: unknown[] }).suppliers).toHaveLength(2);
  });

  it('422 展示逐行错误、行号、字段与原因，并提示整批未写入', async () => {
    server.use(
      http.post(/\/api\/v1\/suppliers\/import$/, () =>
        HttpResponse.json(
          {
            type: 'about:blank',
            title: '请求参数校验失败',
            status: 422,
            code: 'VALIDATION_FAILED',
            detail: '供应商导入存在结构性错误，整批未写入。',
            traceId: 'import-trace',
            fieldErrors: [
              {
                field: 'suppliers[2].externalId',
                message: 'externalId 不能为空',
                code: 'REQUIRED',
              },
            ],
            details: {
              invalidRows: [
                {
                  index: 2,
                  externalId: null,
                  errors: [
                    { field: 'externalId', code: 'REQUIRED', message: 'externalId 不能为空' },
                  ],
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
              ],
            },
          },
          {
            status: 422,
            headers: {
              'Content-Type': 'application/problem+json',
              'X-Trace-Id': 'import-trace',
            },
          },
        ),
      ),
    );

    renderPage();
    await pasteAndSubmit(JSON.stringify(supplierImportDraft));

    expect(
      await screen.findByText('整批未写入，请修正后重新导入'),
    ).toBeInTheDocument();
    expect(screen.getByText('import-trace')).toBeInTheDocument();
    expect(screen.getByRole('cell', { name: '3' })).toBeInTheDocument();
    expect(screen.getByText('externalId 不能为空')).toBeInTheDocument();
    expect(
      screen.getByText('status 必须是 ACTIVE、INACTIVE 或 BLACKLISTED'),
    ).toBeInTheDocument();
    expect(screen.getByText('EXT-0006')).toBeInTheDocument();
  });

  it('本地 JSON 无法解析时不发起导入请求', async () => {
    renderPage();
    await pasteAndSubmit('{ not json');

    expect(
      await screen.findByText('JSON 无法解析，请检查文件或粘贴内容。'),
    ).toBeInTheDocument();
  });

  it('缺少 supplier:import 时隐藏导入按钮', () => {
    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      allowedActions: ['supplier:read'],
    });

    renderPage();

    expect(screen.queryByRole('button', { name: /开始导入/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /返回供应商列表/ })).toBeInTheDocument();
  });

  it('本地校验發現缺少 syncedAt 时不提交', async () => {
    renderPage();
    await pasteAndSubmit(JSON.stringify({ suppliers: [{ externalId: 'EXT-1' }] }));

    expect(await screen.findByText('缺少 syncedAt 快照时间。')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByText('导入完成')).not.toBeInTheDocument();
    });
  });
});

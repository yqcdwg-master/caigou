import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  categoryActiveFixture,
  categoryInactiveFixture,
} from '../../test/fixtures/baseData';
import { meFixture } from '../../test/fixtures/me';
import { server } from '../../test/mocks/server';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { BaseDataPage } from './BaseDataPage';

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
    allowedActions: ['base_data:read', 'base_data:manage'],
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
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <BaseDataPage type="categories" />
    </QueryClientProvider>,
  );
}

function listResponse(data = [categoryActiveFixture]) {
  return HttpResponse.json({
    data,
    page: { number: 0, size: 20, totalElements: data.length, totalPages: 1 },
  });
}

describe('BaseDataPage', () => {
  it('默认只查启用项且不传组织参数；开关可切换为 ALL', async () => {
    const user = userEvent.setup();
    const requests: URL[] = [];
    server.use(
      http.get(/\/api\/v1\/base-data\/[^/?]+(?:\?.*)?$/, ({ request }) => {
        const url = new URL(request.url);
        requests.push(url);
        return listResponse(
          url.searchParams.get('status') === 'ALL'
            ? [categoryActiveFixture, categoryInactiveFixture]
            : [categoryActiveFixture],
        );
      }),
    );

    renderPage();

    expect(await screen.findByText('IT 硬件')).toBeInTheDocument();
    expect(requests.at(-1)?.searchParams.get('status')).toBe('ACTIVE');
    expect(requests.at(-1)?.searchParams.has('orgId')).toBe(false);

    await user.click(screen.getByRole('switch'));

    expect(await screen.findByText('IT 服务')).toBeInTheDocument();
    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('status')).toBe('ALL');
    });
  });

  it('无 base_data:manage 时隐藏新增、编辑与停用入口', async () => {
    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      allowedActions: ['base_data:read'],
    });

    renderPage();

    await screen.findByText('IT 硬件');
    expect(screen.queryByRole('button', { name: /新\s*增/ })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /编\s*辑/ })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /停\s*用/ })).not.toBeInTheDocument();
  });

  it('编辑提交携带 If-Match，且不提交编码与组织', async () => {
    const user = userEvent.setup();
    let header: string | null = null;
    let body: unknown;
    server.use(
      http.put(/\/api\/v1\/base-data\/[^/]+\/[^/]+$/, async ({ request }) => {
        header = request.headers.get('If-Match');
        body = await request.json();
        return HttpResponse.json({ ...categoryActiveFixture, version: 2 });
      }),
    );

    renderPage();
    await screen.findByText('IT 硬件');

    await user.click(screen.getByRole('button', { name: /编\s*辑/ }));
    const nameInput = await screen.findByRole('textbox', { name: '名称' });
    await user.clear(nameInput);
    await user.type(nameInput, 'IT 硬件（新）');
    await user.click(screen.getByRole('button', { name: /保\s*存/ }));

    await waitFor(() => {
      expect(header).toBe('"1"');
    });
    expect(body).toEqual({ name: 'IT 硬件（新）', goodsOrService: 'GOODS' });
  }, 20_000);

  it('409 版本冲突会重新拉取详情刷新表单，不静默覆盖', async () => {
    const user = userEvent.setup();
    server.use(
      http.put(/\/api\/v1\/base-data\/[^/]+\/[^/]+$/, () =>
        HttpResponse.json(
          {
            type: 'about:blank',
            title: '版本冲突',
            status: 409,
            code: 'VERSION_CONFLICT',
            detail: '数据已被他人修改，请刷新后重试。',
            traceId: 'conflict-trace',
            details: {
              currentVersion: 2,
              current: { id: categoryActiveFixture.id, name: '服务端最新名称', version: 2 },
            },
          },
          {
            status: 409,
            headers: { 'Content-Type': 'application/problem+json' },
          },
        ),
      ),
      http.get(/\/api\/v1\/base-data\/[^/]+\/[^/]+$/, () =>
        HttpResponse.json({
          ...categoryActiveFixture,
          name: '服务端最新名称',
          version: 2,
        }),
      ),
    );

    renderPage();
    await screen.findByText('IT 硬件');

    await user.click(screen.getByRole('button', { name: /编\s*辑/ }));
    const nameInput = await screen.findByRole('textbox', { name: '名称' });
    await user.clear(nameInput);
    await user.type(nameInput, '我的修改');
    await user.click(screen.getByRole('button', { name: /保\s*存/ }));

    expect(await screen.findByText('版本冲突')).toBeInTheDocument();
    await waitFor(() => {
      expect(
        (screen.getByRole('textbox', { name: '名称' }) as HTMLInputElement).value,
      ).toBe('服务端最新名称');
    });
  }, 20_000);

  it('新增时组织选项仅来自 /me 授权组织', async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByText('IT 硬件');

    await user.click(screen.getByRole('button', { name: /新\s*增/ }));
    await user.click(await screen.findByRole('combobox', { name: '所属组织' }));

    expect((await screen.findAllByText('总部（ORG-HQ）')).length).toBeGreaterThan(0);
  }, 20_000);
});

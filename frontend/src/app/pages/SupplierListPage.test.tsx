import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { MemoryRouter } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { meFixture } from '../../test/fixtures/me';
import { supplierListFixture } from '../../test/fixtures/suppliers';
import { server } from '../../test/mocks/server';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { SupplierListPage } from './SupplierListPage';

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
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <SupplierListPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('SupplierListPage', () => {
  it('以文字展示启用、停用与黑名单风险，不仅依赖颜色', async () => {
    renderPage();

    expect(await screen.findByText('华东示例供应商')).toBeInTheDocument();
    expect(screen.getByText('启用')).toBeInTheDocument();
    expect(screen.getByText('停用（不得用于新邀请）')).toBeInTheDocument();
    expect(screen.getByText('黑名单（不得邀请和授标）')).toBeInTheDocument();
    expect(screen.getByText('状态为导入快照')).toBeInTheDocument();
  });

  it('仅有 supplier:read 时隐藏导入按钮', async () => {
    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      allowedActions: ['supplier:read'],
    });

    renderPage();

    await screen.findByText('华东示例供应商');
    expect(screen.queryByRole('button', { name: /导入供应商/ })).not.toBeInTheDocument();
  });

  it('详情抽屉展示联系人与主联系人标记', async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByText('华东示例供应商');

    await user.click(screen.getAllByText('详情')[0] as HTMLElement);

    expect(await screen.findByText('zhang@example.com')).toBeInTheDocument();
    expect(screen.getByText('张三')).toBeInTheDocument();
    expect(screen.getAllByText('主联系人').length).toBeGreaterThan(0);
  });

  it('搜索请求只携带白名单参数，不传组织或部门', async () => {
    const user = userEvent.setup();
    const requests: URL[] = [];
    server.use(
      http.get(/\/api\/v1\/suppliers(?:\?.*)?$/, ({ request }) => {
        requests.push(new URL(request.url));
        return HttpResponse.json(supplierListFixture);
      }),
    );

    renderPage();
    await screen.findByText('华东示例供应商');

    await user.type(
      screen.getByPlaceholderText('按名称、编码、外部 ID 或统一编码搜索'),
      'SUP-0001',
    );
    await user.keyboard('{Enter}');

    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('keyword')).toBe('SUP-0001');
    });
    expect(requests.at(-1)?.searchParams.has('orgId')).toBe(false);
    expect(requests.at(-1)?.searchParams.has('deptId')).toBe(false);
    expect(requests.at(-1)?.searchParams.get('sort')).toBe('name,asc');
  });
});

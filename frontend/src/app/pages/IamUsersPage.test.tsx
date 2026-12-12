import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { iamUserListFixture, iamUserSecondPageFixture } from '../../test/fixtures/iamUsers';
import { meFixture } from '../../test/fixtures/me';
import { server } from '../../test/mocks/server';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { IamUsersPage } from './IamUsersPage';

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
    allowedActions: meFixture.allowedActions,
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
      <IamUsersPage />
    </QueryClientProvider>,
  );
}

describe('IamUsersPage', () => {
  it('渲染列表数据，并按 allowedActions 显示管理按钮', async () => {
    renderPage();

    expect(await screen.findByText('王采购')).toBeInTheDocument();
    expect(screen.getByText('buyer@example.com')).toBeInTheDocument();
    expect(screen.getByText('停用用户')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /新建用户/ })).toBeInTheDocument();
  });

  it('allowedActions 不含 iam_user:manage 时隐藏管理按钮', async () => {
    setMockSession({ isAuthenticated: true, principal: meFixture, allowedActions: [] });

    renderPage();

    expect(await screen.findByText('王采购')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /新建用户/ })).not.toBeInTheDocument();
  });

  it('403 展示 ProblemAlert 的 code、detail 与 traceId，页面不崩溃', async () => {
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
            headers: {
              'Content-Type': 'application/problem+json',
              'X-Trace-Id': 'header-trace',
            },
          },
        ),
      ),
    );

    renderPage();

    expect(await screen.findByText('ACCESS_DENIED')).toBeInTheDocument();
    expect(screen.getByText('当前账号无权访问 IAM 用户目录。')).toBeInTheDocument();
    expect(screen.getByText('forbidden-trace')).toBeInTheDocument();
    // 页面标题仍在，未整体崩溃。
    expect(screen.getByText('IAM 用户')).toBeInTheDocument();
  });

  it('搜索提交后携带 q 参数并回到第一页', async () => {
    const user = userEvent.setup();
    const requests: URL[] = [];
    server.use(
      http.get(/\/api\/v1\/iam\/users$/, ({ request }) => {
        requests.push(new URL(request.url));
        return HttpResponse.json(iamUserListFixture);
      }),
    );

    renderPage();
    await screen.findByText('王采购');

    await user.type(screen.getByPlaceholderText('按显示名或邮箱搜索'), 'buyer');
    await user.keyboard('{Enter}');

    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('q')).toBe('buyer');
    });
    expect(requests.at(-1)?.searchParams.get('page')).toBe('0');
    expect(requests.at(-1)?.searchParams.get('sort')).toBe('displayName,asc');
  });

  it('分页切换请求下一页', async () => {
    const user = userEvent.setup();
    const requests: URL[] = [];
    server.use(
      http.get(/\/api\/v1\/iam\/users$/, ({ request }) => {
        const url = new URL(request.url);
        requests.push(url);
        if (url.searchParams.get('page') === '1') {
          return HttpResponse.json(iamUserSecondPageFixture);
        }
        return HttpResponse.json({
          ...iamUserListFixture,
          page: { number: 0, size: 20, totalElements: 21, totalPages: 2 },
        });
      }),
    );

    renderPage();
    await screen.findByText('王采购');

    await user.click(screen.getByRole('button', { name: 'Page 2' }));

    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('page')).toBe('1');
    });
    expect(await screen.findByText('钱审计')).toBeInTheDocument();
  });
});

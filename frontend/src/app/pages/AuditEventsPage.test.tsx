import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import type { AuditEvent } from '../../shared/api/auditEvents';
import { meFixture } from '../../test/fixtures/me';
import { server } from '../../test/mocks/server';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { AuditEventsPage } from './AuditEventsPage';

vi.mock('../auth/AuthProvider', () => import('../../test/mocks/oidc'));

const firstEvent: AuditEvent = {
  id: 'audit-1',
  traceId: 'trace-1',
  actorId: 'actor-1',
  action: 'attachment.revoked',
  aggregateType: 'attachment',
  aggregateId: 'attachment-1',
  beforeJson: { status: 'CLEAN' },
  afterJson: { status: 'REVOKED' },
  reason: '误传',
  ipAddress: '127.0.0.1',
  occurredAt: '2026-12-13T10:00:00Z',
};

const secondEvent: AuditEvent = {
  ...firstEvent,
  id: 'audit-2',
  traceId: 'trace-2',
  action: 'attachment.linked',
  occurredAt: '2026-12-13T09:00:00Z',
};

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
    allowedActions: ['audit:read', 'audit:export'],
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
      <AuditEventsPage />
    </QueryClientProvider>,
  );
}

describe('AuditEventsPage', () => {
  it('按组合条件查询并按服务端游标前后翻页', async () => {
    const user = userEvent.setup();
    const requests: URL[] = [];
    server.use(
      http.get(/\/api\/v1\/audit-events$/, ({ request }) => {
        const url = new URL(request.url);
        requests.push(url);
        if (url.searchParams.get('cursor') === 'next-page') {
          return HttpResponse.json({
            data: [secondEvent],
            page: { nextCursor: null },
          });
        }
        return HttpResponse.json({
          data: [firstEvent],
          page: { nextCursor: 'next-page' },
        });
      }),
    );

    renderPage();
    expect(await screen.findByText('attachment.revoked')).toBeInTheDocument();

    await user.type(screen.getByLabelText('业务对象类型'), 'attachment');
    await user.type(screen.getByLabelText('动作'), 'attachment.revoked');
    fireEvent.change(screen.getByLabelText('开始时间'), {
      target: { value: '2026-12-13T08:00' },
    });
    await user.click(screen.getByRole('button', { name: /查\s*询/ }));

    await waitFor(() => {
      expect(requests.at(-1)?.searchParams.get('aggregateType')).toBe('attachment');
    });
    expect(requests.at(-1)?.searchParams.get('action')).toBe('attachment.revoked');
    expect(requests.at(-1)?.searchParams.get('occurredFrom')).toBe(
      new Date('2026-12-13T08:00').toISOString(),
    );
    expect(requests.at(-1)?.searchParams.get('cursor')).toBeNull();

    await user.click(screen.getByRole('button', { name: '下一页' }));
    expect(await screen.findByText('attachment.linked')).toBeInTheDocument();
    expect(requests.at(-1)?.searchParams.get('cursor')).toBe('next-page');
    expect(screen.getByText('第 2 页')).toBeInTheDocument();

    const requestCountBeforeBack = requests.length;
    await user.click(screen.getByRole('button', { name: '上一页' }));
    expect(await screen.findByText('attachment.revoked')).toBeInTheDocument();
    expect(requests).toHaveLength(requestCountBeforeBack);
    expect(screen.getByText('第 1 页')).toBeInTheDocument();
  });

  it('403 显示错误码、详情和追踪 ID', async () => {
    server.use(
      http.get(/\/api\/v1\/audit-events$/, () =>
        HttpResponse.json(
          {
            type: 'about:blank',
            title: '缺少访问权限',
            status: 403,
            code: 'ACCESS_DENIED',
            detail: '当前账号无权查询审计事件。',
            traceId: 'audit-denied-trace',
          },
          { status: 403, headers: { 'Content-Type': 'application/problem+json' } },
        ),
      ),
    );

    renderPage();

    expect(await screen.findByText('ACCESS_DENIED')).toBeInTheDocument();
    expect(screen.getByText('当前账号无权查询审计事件。')).toBeInTheDocument();
    expect(screen.getByText('audit-denied-trace')).toBeInTheDocument();
  });

  it('非法游标报错时保留上一页结果', async () => {
    server.use(
      http.get(/\/api\/v1\/audit-events$/, ({ request }) => {
        const url = new URL(request.url);
        if (url.searchParams.get('cursor') === 'invalid-cursor') {
          return HttpResponse.json(
            {
              type: 'about:blank',
              title: '游标无效',
              status: 422,
              code: 'VALIDATION_FAILED',
              detail: '分页游标无效，请重新查询。',
              traceId: 'invalid-cursor-trace',
            },
            {
              status: 422,
              headers: { 'Content-Type': 'application/problem+json' },
            },
          );
        }
        return HttpResponse.json({
          data: [firstEvent],
          page: { nextCursor: 'invalid-cursor' },
        });
      }),
    );

    renderPage();
    expect(await screen.findByText('attachment.revoked')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '下一页' }));

    expect(await screen.findByText('VALIDATION_FAILED')).toBeInTheDocument();
    expect(screen.getByText('invalid-cursor-trace')).toBeInTheDocument();
    expect(screen.getByText('attachment.revoked')).toBeInTheDocument();
    expect(screen.getByText('第 1 页')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '上一页' })).toBeDisabled();
  });

  it('导出使用已应用筛选而非尚未提交的表单值', async () => {
    const user = userEvent.setup();
    let exportUrl: URL | undefined;
    server.use(
      http.get(/\/api\/v1\/audit-events$/, () =>
        HttpResponse.json({ data: [firstEvent], page: { nextCursor: null } }),
      ),
      http.get(/\/api\/v1\/audit-events\/export$/, ({ request }) => {
        exportUrl = new URL(request.url);
        return new HttpResponse('occurred_at,action\n', {
          status: 200,
          headers: {
            'Content-Type': 'text/csv',
            'Content-Disposition': 'attachment; filename="audit-events.csv"',
          },
        });
      }),
    );
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      value: vi.fn(() => 'blob:audit'),
    });
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      value: vi.fn(),
    });
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => undefined);

    renderPage();
    await screen.findByText('attachment.revoked');
    await user.type(screen.getByLabelText('动作'), 'not.yet.applied');
    await user.click(screen.getByRole('button', { name: '导出 CSV' }));

    await waitFor(() => expect(click).toHaveBeenCalledOnce());
    expect(exportUrl?.searchParams.get('action')).toBeNull();
  });

  it('无 audit:export 时隐藏导出，导出超限显示错误', async () => {
    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      allowedActions: ['audit:read'],
    });
    server.use(
      http.get(/\/api\/v1\/audit-events$/, () =>
        HttpResponse.json({ data: [], page: { nextCursor: null } }),
      ),
    );

    const { unmount } = renderPage();
    await screen.findByText('没有符合条件的审计记录');
    expect(screen.queryByRole('button', { name: '导出 CSV' })).not.toBeInTheDocument();
    unmount();

    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      allowedActions: ['audit:read', 'audit:export'],
    });
    server.use(
      http.get(/\/api\/v1\/audit-events\/export$/, () =>
        HttpResponse.json(
          {
            type: 'about:blank',
            title: '导出记录过多',
            status: 422,
            code: 'EXPORT_TOO_LARGE',
            detail: '请缩小筛选范围。',
            traceId: 'export-trace',
          },
          { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
        ),
      ),
    );

    renderPage();
    await screen.findByText('没有符合条件的审计记录');
    await userEvent.setup().click(screen.getByRole('button', { name: '导出 CSV' }));
    expect(await screen.findByText('EXPORT_TOO_LARGE')).toBeInTheDocument();
    expect(screen.getByText('export-trace')).toBeInTheDocument();
  });
});

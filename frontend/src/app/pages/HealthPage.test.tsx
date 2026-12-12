import '@testing-library/jest-dom/vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { healthReadyFixture } from '../../test/fixtures/health';
import { notFoundProblem, notReadyProblem } from '../../test/fixtures/problem';
import { server } from '../../test/mocks/server';
import { HealthPage } from './HealthPage';

function renderHealthPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <HealthPage />
    </QueryClientProvider>,
  );
}

beforeAll(() => {
  if (typeof window.matchMedia !== 'function') {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: (query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: () => {},
        removeListener: () => {},
        addEventListener: () => {},
        removeEventListener: () => {},
        dispatchEvent: () => false,
      }),
    });
  }
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:5173/api/v1');
  server.listen({ onUnhandledRequest: 'error' });
  // jsdom 的 AbortSignal 与 Node fetch 不兼容；MSW 已拦截请求，集成测试中忽略 signal。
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

describe('HealthPage', () => {
  it('展示 live/ready 成功状态、revision 和 traceId', async () => {
    renderHealthPage();

    expect(await screen.findByText('采购系统 MVP')).toBeInTheDocument();
    expect(screen.getByText('0.1.0')).toBeInTheDocument();
    expect(screen.getByText('20261212_0001')).toBeInTheDocument();
    expect(screen.getAllByText('追踪 ID')).toHaveLength(2);
    expect(
      screen.getAllByText(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i),
    ).toHaveLength(2);
  });

  it('ready 返回 503 NOT_READY 时展示问题详情和 traceId', async () => {
    server.use(
      http.get(/\/api\/v1\/health\/ready$/, () =>
        HttpResponse.json(notReadyProblem, {
          status: 503,
          headers: {
            'Content-Type': 'application/problem+json',
            'X-Trace-Id': 'header-trace',
          },
        }),
      ),
    );

    renderHealthPage();

    expect(await screen.findByText('NOT_READY')).toBeInTheDocument();
    expect(screen.getByText('Service Unavailable')).toBeInTheDocument();
    expect(screen.getByText('503')).toBeInTheDocument();
    expect(screen.getByText('ready-trace')).toBeInTheDocument();
    // live 成功分支仍正常渲染，页面不崩溃。
    expect(screen.getByText('采购系统 MVP')).toBeInTheDocument();
  });

  it('live 返回 404 RESOURCE_NOT_FOUND 时展示问题详情', async () => {
    server.use(
      http.get(/\/api\/v1\/health\/live$/, () =>
        HttpResponse.json(notFoundProblem, {
          status: 404,
          headers: {
            'Content-Type': 'application/problem+json',
            'X-Trace-Id': 'header-trace',
          },
        }),
      ),
    );

    renderHealthPage();

    expect(await screen.findByText('RESOURCE_NOT_FOUND')).toBeInTheDocument();
    expect(screen.getByText('Not Found')).toBeInTheDocument();
    expect(screen.getByText('404')).toBeInTheDocument();
    expect(screen.getByText('not-found-trace')).toBeInTheDocument();
    // ready 成功分支仍正常渲染。
    expect(screen.getByText('20261212_0001')).toBeInTheDocument();
  });

  it('点击重试按钮重新发起就绪检查请求', async () => {
    const user = userEvent.setup();
    let readyCalls = 0;

    server.use(
      http.get(/\/api\/v1\/health\/ready$/, () => {
        readyCalls += 1;
        if (readyCalls === 1) {
          return HttpResponse.json(notReadyProblem, {
            status: 503,
            headers: { 'Content-Type': 'application/problem+json' },
          });
        }
        return HttpResponse.json(healthReadyFixture);
      }),
    );

    renderHealthPage();

    expect(await screen.findByText('NOT_READY')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /重\s*试/ }));

    expect(await screen.findByText('20261212_0001')).toBeInTheDocument();
    expect(readyCalls).toBe(2);
  });
});

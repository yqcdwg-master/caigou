import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { fxRateFixture } from '../../test/fixtures/fxRates';
import { meFixture } from '../../test/fixtures/me';
import { server } from '../../test/mocks/server';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { FxRatesPage } from './FxRatesPage';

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
    allowedActions: ['fx_rate:read', 'fx_rate:register'],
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
      <FxRatesPage />
    </QueryClientProvider>,
  );
}

async function selectOption(
  user: ReturnType<typeof userEvent.setup>,
  fieldName: string,
  optionTitle: string,
): Promise<void> {
  const combobox = screen.getByRole('combobox', { name: fieldName });
  // antd Select 在 selector 容器的 mousedown 上展开下拉。userEvent 的指针事件序列
  // 在 CI 的 jsdom 下偶发不触发展开，这里直接发送 mousedown，稳定复现用户操作。
  fireEvent.mouseDown(combobox);
  await waitFor(() => {
    expect(combobox).toHaveAttribute('aria-expanded', 'true');
  });
  const options = await screen.findAllByTitle(optionTitle);
  await user.click(options[options.length - 1] as HTMLElement);
  await waitFor(() => {
    expect(combobox).toHaveAttribute('aria-expanded', 'false');
  });
}

async function fillCurrencies(user: ReturnType<typeof userEvent.setup>): Promise<void> {
  await selectOption(user, '基准币种', 'CNY 人民币');
  await selectOption(user, '报价币种', 'USD 美元');
}

async function fillRateDate(
  user: ReturnType<typeof userEvent.setup>,
  value: string,
): Promise<void> {
  const dateInput = document.querySelector<HTMLInputElement>(
    'input[aria-label="汇率日期"]',
  );
  if (!dateInput) {
    throw new Error('找不到汇率日期输入框');
  }
  await user.click(dateInput);
  fireEvent.change(dateInput, { target: { value } });
  fireEvent.keyDown(dateInput, { key: 'Enter', code: 'Enter', keyCode: 13 });
  fireEvent.blur(dateInput);
}

describe('FxRatesPage', () => {
  it('列表以字符串原样展示汇率，且不提供附件上传控件', async () => {
    renderPage();

    expect(await screen.findByText('7.1234000000')).toBeInTheDocument();
    expect(screen.getByText(fxRateFixture.source)).toBeInTheDocument();
    expect(document.querySelector('input[type="file"]')).toBeNull();
    expect(screen.queryByRole('button', { name: /上传/ })).not.toBeInTheDocument();
  });

  it('缺少 fx_rate:register 时隐藏登记按钮', async () => {
    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      allowedActions: ['fx_rate:read'],
    });

    renderPage();

    await screen.findByText('7.1234000000');
    expect(screen.queryByRole('button', { name: /登记汇率/ })).not.toBeInTheDocument();
  });

  it('非法汇率（指数记法）被客户端拦截，不发送请求', async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByText('7.1234000000');

    await user.click(screen.getByRole('button', { name: /登记汇率/ }));
    await fillCurrencies(user);
    await user.type(screen.getByLabelText('汇率'), '1e-3');
    await fillRateDate(user, '2026-12-10');
    await user.type(screen.getByLabelText('来源'), '测试来源');
    await user.click(
      within(await screen.findByRole('dialog')).getByRole('button', { name: /登\s*记/ }),
    );

    expect(
      await screen.findByText(
        '汇率必须为最多 10 位整数、10 位小数的正数，且不能使用指数记法',
      ),
    ).toBeInTheDocument();
  }, 20_000);

  it('登记请求的 rate 为字符串且不包含 attachmentId', async () => {
    const user = userEvent.setup();
    let body: Record<string, unknown> | undefined;
    server.use(
      http.post(/\/api\/v1\/fx-rates$/, async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json(
          { ...fxRateFixture, ...body },
          { status: 201 },
        );
      }),
    );

    renderPage();
    await screen.findByText('7.1234000000');

    await user.click(screen.getByRole('button', { name: /登记汇率/ }));
    await fillCurrencies(user);
    await user.type(screen.getByLabelText('汇率'), '7.1234');
    await fillRateDate(user, '2026-12-10');
    await user.type(screen.getByLabelText('来源'), '中国外汇交易中心 2026-12-10 中间价');
    await user.click(
      within(await screen.findByRole('dialog')).getByRole('button', { name: /登\s*记/ }),
    );

    await waitFor(() => {
      expect(body?.rate).toBe('7.1234');
    });
    expect(typeof body?.rate).toBe('string');
    expect(body && 'attachmentId' in body).toBe(false);
    expect(body?.rateDate).toBe('2026-12-10');
    expect(await screen.findByText('汇率依据已登记')).toBeInTheDocument();
  }, 20_000);
});

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { ConfigProvider } from 'antd';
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
    // 测试包装仅在本用例内禁用 antd 动效（motion token + button wave），
    // 不修改 FxRatesPage 或全局主题，避免慢速 CI 为动画等待额外付费。
    <ConfigProvider theme={{ token: { motion: false } }} wave={{ disabled: true }}>
      <QueryClientProvider client={queryClient}>
        <FxRatesPage />
      </QueryClientProvider>
    </ConfigProvider>,
  );
}

// 所有表单交互统一使用 fireEvent，避免指针/键盘模拟序列在 CI 的 jsdom 下过慢
// 或触发 20s 超时；事件仍冒泡到 antd 内部逻辑，业务断言保持不变。
async function selectOption(fieldName: string, optionTitle: string): Promise<void> {
  // 用 aria-label 精确定位表单内下拉，避免 getByRole 可访问名称计算的高开销。
  const combobox = document.querySelector<HTMLElement>(
    `input[aria-label="${fieldName}"]`,
  );
  if (!combobox) {
    throw new Error(`找不到币种下拉：${fieldName}`);
  }
  // antd Select 在 selector 容器的 mousedown 上展开下拉，直接派发 mousedown 稳定触发。
  fireEvent.mouseDown(combobox);
  // 仅在上一步打开的下拉内按 title 精确取选项，避免全文档 title 遍历。
  const option = await waitFor(() => {
    const nodes = document.querySelectorAll<HTMLElement>(
      `.ant-select-item-option[title="${optionTitle}"]`,
    );
    if (nodes.length === 0) {
      throw new Error(`下拉选项未渲染：${optionTitle}`);
    }
    return nodes[nodes.length - 1];
  });
  fireEvent.click(option);
  // 不再等待 aria-expanded 关闭动画，改为等待本次选择已反映到选中项文本，
  // 既证明选择生效，又不为空等 antd 关闭动画付出固定成本。
  const select = combobox.closest('.ant-select');
  await waitFor(() => {
    const content = select?.querySelector('.ant-select-content');
    expect(content?.textContent).toBe(optionTitle);
  });
}

async function fillCurrencies(): Promise<void> {
  await selectOption('基准币种', 'CNY 人民币');
  await selectOption('报价币种', 'USD 美元');
}

function fillRateDate(value: string): void {
  const dateInput = document.querySelector<HTMLInputElement>(
    'input[aria-label="汇率日期"]',
  );
  if (!dateInput) {
    throw new Error('找不到汇率日期输入框');
  }
  // 不打开 DatePicker 日历弹层（避免渲染整月日历与动效），
  // rc-picker 会在 change 时按 format 解析并提交值，再用 Enter/blur 收尾。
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
    renderPage();
    await screen.findByText('7.1234000000');

    // 用文本定位“登记汇率”按钮，避免可访问名称遍历开销。
    fireEvent.click(screen.getByText('登记汇率'));
    const dialog = await screen.findByRole('dialog');
    await fillCurrencies();
    fireEvent.change(screen.getByLabelText('汇率'), { target: { value: '1e-3' } });
    fillRateDate('2026-12-10');
    fireEvent.change(screen.getByLabelText('来源'), { target: { value: '测试来源' } });
    fireEvent.click(within(dialog).getByRole('button', { name: /登\s*记/ }));

    expect(
      await screen.findByText(
        '汇率必须为最多 10 位整数、10 位小数的正数，且不能使用指数记法',
      ),
    ).toBeInTheDocument();
  }, 20_000);

  it('登记请求的 rate 为字符串且不包含 attachmentId', async () => {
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

    fireEvent.click(screen.getByText('登记汇率'));
    const dialog = await screen.findByRole('dialog');
    await fillCurrencies();
    fireEvent.change(screen.getByLabelText('汇率'), { target: { value: '7.1234' } });
    fillRateDate('2026-12-10');
    fireEvent.change(screen.getByLabelText('来源'), {
      target: { value: '中国外汇交易中心 2026-12-10 中间价' },
    });
    fireEvent.click(within(dialog).getByRole('button', { name: /登\s*记/ }));

    await waitFor(() => {
      expect(body?.rate).toBe('7.1234');
    });
    expect(typeof body?.rate).toBe('string');
    expect(body && 'attachmentId' in body).toBe(false);
    expect(body?.rateDate).toBe('2026-12-10');
    expect(await screen.findByText('汇率依据已登记')).toBeInTheDocument();
  }, 20_000);
});

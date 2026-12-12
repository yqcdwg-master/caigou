import { http, HttpResponse } from 'msw';
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { fxRateFixture } from '../../test/fixtures/fxRates';
import { server } from '../../test/mocks/server';
import { buildFxRateListQuery, isValidRateString, registerFxRate } from './fxRates';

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

describe('buildFxRateListQuery', () => {
  it('默认按汇率日期降序并携带币种筛选', () => {
    const search = new URLSearchParams(
      buildFxRateListQuery({ baseCurrency: 'CNY', quoteCurrency: 'USD' }).split('?')[1],
    );

    expect(search.get('baseCurrency')).toBe('CNY');
    expect(search.get('quoteCurrency')).toBe('USD');
    expect(search.get('sort')).toBe('rateDate,desc');
  });
});

describe('isValidRateString', () => {
  it.each(['7.1234', '7.1234000000', '1234567890.1234567890', '0.0000000001', '1'])(
    '接受合法十进制字符串 %s',
    (value) => {
      expect(isValidRateString(value)).toBe(true);
    },
  );

  it.each([
    '',
    '0',
    '0.0000000000',
    '-1',
    '1e-3',
    'NaN',
    'Infinity',
    '12345678901',
    '1.12345678901',
    '7.',
    '.5',
  ])('拒绝非法值 %s', (value) => {
    expect(isValidRateString(value)).toBe(false);
  });
});

describe('registerFxRate', () => {
  it('请求体保持 rate 为字符串，且不发送 attachmentId', async () => {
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

    const created = await registerFxRate({
      baseCurrency: 'CNY',
      quoteCurrency: 'USD',
      rate: '7.1234',
      rateDate: '2026-12-10',
      source: '中国外汇交易中心 2026-12-10 中间价',
    });

    expect(body?.rate).toBe('7.1234');
    expect(typeof body?.rate).toBe('string');
    expect(body && 'attachmentId' in body).toBe(false);
    expect(created.rate).toBe('7.1234');
  });
});

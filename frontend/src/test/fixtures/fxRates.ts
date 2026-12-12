import type { FxRate, FxRateListResponse } from '../../shared/api/fxRates';

export const fxRateFixture: FxRate = {
  id: 'e1111111-1111-4111-8111-111111111111',
  baseCurrency: 'CNY',
  quoteCurrency: 'USD',
  rate: '7.1234000000',
  rateDate: '2026-12-10',
  source: '中国外汇交易中心 2026-12-10 中间价',
  attachmentId: null,
  version: 1,
  createdAt: '2026-12-12T10:00:00+08:00',
};

export const fxRateListFixture: FxRateListResponse = {
  data: [fxRateFixture],
  page: { number: 0, size: 20, totalElements: 1, totalPages: 1 },
};

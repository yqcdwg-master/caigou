import { apiRequest } from './client';
import type { PageInfo } from './suppliers';

/** 手工汇率依据；`rate` 始终为十进制字符串，禁止转为浮点。 */
export interface FxRate {
  id: string;
  baseCurrency: string;
  quoteCurrency: string;
  rate: string;
  rateDate: string;
  source: string;
  attachmentId: string | null;
  version: number;
  createdAt: string;
}

export interface FxRateListResponse {
  data: FxRate[];
  page: PageInfo;
}

export interface FxRateListParams {
  page?: number;
  size?: number;
  baseCurrency?: string;
  quoteCurrency?: string;
  rateDateFrom?: string;
  rateDateTo?: string;
  /** 白名单 `rateDate|createdAt|baseCurrency|quoteCurrency`。 */
  sort?: string;
}

export interface FxRateCreateInput {
  baseCurrency: string;
  quoteCurrency: string;
  /** 十进制字符串，最多 10 位整数与 10 位小数。 */
  rate: string;
  /** `YYYY-MM-DD`。 */
  rateDate: string;
  source: string;
}

const DEFAULT_SORT = 'rateDate,desc';

export function buildFxRateListQuery(params: FxRateListParams = {}): string {
  const search = new URLSearchParams();
  if (params.page !== undefined) {
    search.set('page', String(params.page));
  }
  if (params.size !== undefined) {
    search.set('size', String(params.size));
  }
  if (params.baseCurrency) {
    search.set('baseCurrency', params.baseCurrency);
  }
  if (params.quoteCurrency) {
    search.set('quoteCurrency', params.quoteCurrency);
  }
  if (params.rateDateFrom) {
    search.set('rateDateFrom', params.rateDateFrom);
  }
  if (params.rateDateTo) {
    search.set('rateDateTo', params.rateDateTo);
  }
  const sort = params.sort?.trim();
  search.set('sort', sort && sort !== '' ? sort : DEFAULT_SORT);

  return `/fx-rates?${search.toString()}`;
}

export function listFxRates(params: FxRateListParams = {}): Promise<FxRateListResponse> {
  return apiRequest<FxRateListResponse>(buildFxRateListQuery(params));
}

export function getFxRate(id: string): Promise<FxRate> {
  return apiRequest<FxRate>(`/fx-rates/${encodeURIComponent(id)}`);
}

/** 本期不接受附件；请求体不得包含 `attachmentId`。 */
export function registerFxRate(body: FxRateCreateInput): Promise<FxRate> {
  return apiRequest<FxRate>('/fx-rates', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

const RATE_PATTERN = /^\d{1,10}(\.\d{1,10})?$/;

/**
 * 十进制汇率字符串校验：最多 10 位整数与 10 位小数，且必须大于 0。
 * 全程使用字符串判断，不经过 `Number()`/`parseFloat`，避免精度改变。
 */
export function isValidRateString(value: string): boolean {
  const trimmed = value.trim();
  if (!RATE_PATTERN.test(trimmed)) {
    return false;
  }
  const [integerPart, fractionPart = ''] = trimmed.split('.');
  const hasNonZeroDigit =
    integerPart.replace(/0/g, '') !== '' || fractionPart.replace(/0/g, '') !== '';
  return hasNonZeroDigit;
}

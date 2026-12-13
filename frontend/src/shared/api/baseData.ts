import { apiRequest } from './client';
import type { PageInfo } from './suppliers';

export type BaseDataType = 'categories' | 'uoms' | 'currencies' | 'delivery-locations';
export type BaseDataStatus = 'ACTIVE' | 'INACTIVE';
export type BaseDataStatusFilter = BaseDataStatus | 'ALL';
export type GoodsOrService = 'GOODS' | 'SERVICE';

/** 基础数据资源，按类型只填充适用字段；服务端省略不适用字段。 */
export interface BaseDataRecord {
  id: string;
  orgId?: string;
  orgCode?: string;
  orgName?: string;
  code: string;
  name: string;
  goodsOrService?: GoodsOrService;
  precision?: number;
  minorUnit?: number;
  address?: string;
  status: BaseDataStatus | string;
  version: number;
  createdAt: string;
  updatedAt: string;
}

export interface BaseDataListResponse {
  data: BaseDataRecord[];
  page: PageInfo;
}

export interface BaseDataListParams {
  page?: number;
  size?: number;
  status?: BaseDataStatusFilter;
  keyword?: string;
  /** 白名单 `code|name|status|updatedAt`，格式 `field,asc|desc`。 */
  sort?: string;
}

/** 创建/编辑请求体；编辑时只提交可改字段，编码与组织创建后不可改。 */
export interface BaseDataWriteInput {
  orgId?: string;
  code?: string;
  name?: string;
  goodsOrService?: GoodsOrService;
  precision?: number;
  minorUnit?: number;
  address?: string;
}

const DEFAULT_SORT = 'code,asc';

/** 仅拼接设计允许的查询参数；组织范围完全由服务端按授权计算。 */
export function buildBaseDataListQuery(
  type: BaseDataType,
  params: BaseDataListParams = {},
): string {
  const search = new URLSearchParams();
  if (params.page !== undefined) {
    search.set('page', String(params.page));
  }
  if (params.size !== undefined) {
    search.set('size', String(params.size));
  }
  if (params.status !== undefined) {
    search.set('status', params.status);
  }
  const keyword = params.keyword?.trim();
  if (keyword) {
    search.set('keyword', keyword);
  }
  const sort = params.sort?.trim();
  search.set('sort', sort && sort !== '' ? sort : DEFAULT_SORT);

  const query = search.toString();
  return query === '' ? `/base-data/${type}` : `/base-data/${type}?${query}`;
}

export function listBaseData(
  type: BaseDataType,
  params: BaseDataListParams = {},
): Promise<BaseDataListResponse> {
  return apiRequest<BaseDataListResponse>(buildBaseDataListQuery(type, params));
}

export function getBaseData(type: BaseDataType, id: string): Promise<BaseDataRecord> {
  return apiRequest<BaseDataRecord>(
    `/base-data/${type}/${encodeURIComponent(id)}`,
  );
}

export function createBaseData(
  type: BaseDataType,
  body: BaseDataWriteInput,
): Promise<BaseDataRecord> {
  return apiRequest<BaseDataRecord>(`/base-data/${type}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

/** `If-Match` 使用带引号的版本号，与后端 ETag 契约一致。 */
export function ifMatchValue(version: number): string {
  return `"${version}"`;
}

export function updateBaseData(
  type: BaseDataType,
  id: string,
  body: BaseDataWriteInput,
  version: number,
): Promise<BaseDataRecord> {
  return apiRequest<BaseDataRecord>(`/base-data/${type}/${encodeURIComponent(id)}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      'If-Match': ifMatchValue(version),
    },
    body: JSON.stringify(body),
  });
}

export type BaseDataStatusAction = 'activate' | 'deactivate';

export function changeBaseDataStatus(
  type: BaseDataType,
  id: string,
  action: BaseDataStatusAction,
  version: number,
): Promise<BaseDataRecord> {
  return apiRequest<BaseDataRecord>(
    `/base-data/${type}/${encodeURIComponent(id)}/actions/${action}`,
    {
      method: 'POST',
      headers: { 'If-Match': ifMatchValue(version) },
    },
  );
}

import { apiRequest } from './client';

export type SupplierStatus = 'ACTIVE' | 'INACTIVE' | 'BLACKLISTED';

/** 供应商列表行摘要，camelCase 严格匹配服务端别名输出。 */
export interface SupplierSummary {
  id: string;
  externalId: string;
  code: string;
  name: string;
  unifiedCreditCode: string | null;
  status: SupplierStatus | string;
  syncedAt: string;
  updatedAt: string;
  version: number;
}

export interface SupplierContact {
  id: string;
  name: string;
  email: string | null;
  phone: string | null;
  isPrimary: boolean;
}

export interface SupplierDetail extends SupplierSummary {
  contacts: SupplierContact[];
  createdAt: string;
}

export interface PageInfo {
  number: number;
  size: number;
  totalElements: number;
  totalPages: number;
}

export interface SupplierListResponse {
  data: SupplierSummary[];
  page: PageInfo;
}

export interface SupplierListParams {
  page?: number;
  size?: number;
  /** 1～100 字符，匹配名称/编码/外部 ID/统一编码。 */
  keyword?: string;
  status?: SupplierStatus;
  /** 白名单 `name|code|externalId|status|syncedAt|updatedAt`，格式 `field,asc|desc`。 */
  sort?: string;
}

const DEFAULT_SORT = 'name,asc';

/**
 * 仅拼接设计允许的查询参数。
 * 供应商全局共享，客户端不得传 `orgId`/`deptId` 扩大范围。
 */
export function buildSupplierListQuery(params: SupplierListParams = {}): string {
  const search = new URLSearchParams();
  if (params.page !== undefined) {
    search.set('page', String(params.page));
  }
  if (params.size !== undefined) {
    search.set('size', String(params.size));
  }
  const keyword = params.keyword?.trim();
  if (keyword) {
    search.set('keyword', keyword);
  }
  if (params.status !== undefined) {
    search.set('status', params.status);
  }
  const sort = params.sort?.trim();
  search.set('sort', sort && sort !== '' ? sort : DEFAULT_SORT);

  const query = search.toString();
  return query === '' ? '/suppliers' : `/suppliers?${query}`;
}

export function listSuppliers(
  params: SupplierListParams = {},
): Promise<SupplierListResponse> {
  return apiRequest<SupplierListResponse>(buildSupplierListQuery(params));
}

/** 供应商详情；失效或不存在均返回 problem，由调用方统一展示。 */
export function getSupplier(id: string): Promise<SupplierDetail> {
  return apiRequest<SupplierDetail>(`/suppliers/${encodeURIComponent(id)}`);
}

export interface SupplierImportContactInput {
  name: string;
  email?: string;
  phone?: string;
  isPrimary?: boolean;
}

export interface SupplierImportSupplierInput {
  externalId: string;
  code: string;
  name: string;
  status: SupplierStatus;
  unifiedCreditCode?: string;
  contacts?: SupplierImportContactInput[];
}

export interface SupplierImportRequestBody {
  /** ISO 8601 带时区的快照时间。 */
  syncedAt: string;
  suppliers: SupplierImportSupplierInput[];
}

export interface SupplierImportResult {
  batchId: string;
  imported: number;
  updated: number;
  skippedStale: number;
  warnings: string[];
}

export interface SupplierImportRowError {
  field: string;
  code?: string;
  message: string;
}

export interface SupplierImportInvalidRow {
  index: number;
  externalId: string | null;
  errors: SupplierImportRowError[];
}

/** 提交 JSON 名单；结构错误时服务端返回 422 且整批零写入。 */
export function importSuppliers(
  body: SupplierImportRequestBody,
): Promise<SupplierImportResult> {
  return apiRequest<SupplierImportResult>('/suppliers/import', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function toRowError(value: unknown): SupplierImportRowError | null {
  if (!isRecord(value) || typeof value.field !== 'string' || typeof value.message !== 'string') {
    return null;
  }
  return {
    field: value.field,
    message: value.message,
    code: typeof value.code === 'string' ? value.code : undefined,
  };
}

/** 从 problem `details.invalidRows` 提取逐行错误，忽略不符合契约的条目。 */
export function parseInvalidRows(
  details: Record<string, unknown> | undefined,
): SupplierImportInvalidRow[] {
  const rawRows = details?.invalidRows;
  if (!Array.isArray(rawRows)) {
    return [];
  }

  return rawRows.flatMap((row): SupplierImportInvalidRow[] => {
    if (!isRecord(row) || typeof row.index !== 'number') {
      return [];
    }
    const errors = Array.isArray(row.errors)
      ? row.errors.flatMap((error): SupplierImportRowError[] => {
          const parsed = toRowError(error);
          return parsed ? [parsed] : [];
        })
      : [];
    return [
      {
        index: row.index,
        externalId: typeof row.externalId === 'string' ? row.externalId : null,
        errors,
      },
    ];
  });
}

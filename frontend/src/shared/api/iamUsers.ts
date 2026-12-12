import { apiRequest } from './client';

export type IamUserStatus = 'ACTIVE' | 'DISABLED';

/** IAM 用户列表行摘要，camelCase 严格匹配服务端别名输出。 */
export interface IamUserSummary {
  id: string;
  displayName: string;
  email: string;
  status: string;
  roles: string[];
  orgIds: string[];
  deptIds: string[];
}

export interface IamUserPage {
  number: number;
  size: number;
  totalElements: number;
  totalPages: number;
}

export interface IamUserListResponse {
  data: IamUserSummary[];
  page: IamUserPage;
}

export interface IamUserAssignment {
  roleCode: string;
  roleName: string;
  scopeType: string;
  orgId: string | null;
  orgCode: string | null;
  deptId: string | null;
  deptCode: string | null;
  status: string;
}

export interface IamUserDetail {
  id: string;
  subject: string;
  displayName: string;
  email: string;
  status: string;
  createdAt: string;
  updatedAt: string;
  assignments: IamUserAssignment[];
}

export interface IamUserListParams {
  page?: number;
  size?: number;
  status?: IamUserStatus;
  /** 1～100 字符，按显示名或邮箱不区分大小写包含匹配。 */
  q?: string;
  /** 白名单 `displayName|email|status|createdAt`，格式 `field,asc|desc`。 */
  sort?: string;
}

const DEFAULT_SORT = 'displayName,asc';

/** 仅允许白名单查询参数；组织/部门范围由服务端决定，客户端不得传。 */
function buildListQuery(params: IamUserListParams): string {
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
  const q = params.q?.trim();
  if (q) {
    search.set('q', q);
  }
  const sort = params.sort?.trim();
  search.set('sort', sort && sort !== '' ? sort : DEFAULT_SORT);

  const query = search.toString();
  return query === '' ? '/iam/users' : `/iam/users?${query}`;
}

/** 列表按服务端数据范围过滤；不接受 `orgId`/`deptId` 覆盖参数。 */
export function listIamUsers(params: IamUserListParams = {}): Promise<IamUserListResponse> {
  return apiRequest<IamUserListResponse>(buildListQuery(params));
}

/** 详情；越权或不存在均返回 404，由调用方统一展示 problem。 */
export function getIamUser(id: string): Promise<IamUserDetail> {
  return apiRequest<IamUserDetail>(`/iam/users/${encodeURIComponent(id)}`);
}

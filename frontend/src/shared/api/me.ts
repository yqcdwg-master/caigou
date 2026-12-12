import { apiRequest } from './client';

/** `GET /me` 用户标识字段，camelCase 与服务端别名输出严格一致。 */
export interface MeUser {
  id: string;
  subject: string;
  displayName: string;
  email: string;
  status: string;
}

export interface MeOrganization {
  id: string;
  code: string;
  name: string;
}

export interface MeDepartment {
  id: string;
  code: string;
  name: string;
}

export interface MeRole {
  code: string;
  name: string;
}

export interface MeScope {
  type: string;
  orgId: string | null;
  deptId: string | null;
}

export interface MeResponse {
  user: MeUser;
  organizations: MeOrganization[];
  departments: MeDepartment[];
  roles: MeRole[];
  scopes: MeScope[];
  /** 全局动作集合，仅用于展示层，不据此推断业务权限。 */
  allowedActions: string[];
}

/** 读取当前用户、组织、角色与 `allowedActions`。 */
export function getMe(): Promise<MeResponse> {
  return apiRequest<MeResponse>('/me');
}

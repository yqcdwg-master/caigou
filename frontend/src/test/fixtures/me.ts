import type { MeResponse } from '../../shared/api/me';

/** 开发管理员 `/me` 夹具，字段与后端 camelCase 别名输出一致。 */
export const meFixture: MeResponse = {
  user: {
    id: '0b8e0f2a-6e37-5b7f-9a3a-0f4f4f4f4f4f',
    subject: 'dev-admin',
    displayName: '管理员',
    email: 'admin@example.com',
    status: 'ACTIVE',
  },
  organizations: [{ id: '0f1f2f3f-1111-4a2b-8c3d-000000000001', code: 'ORG-HQ', name: '总部' }],
  departments: [],
  roles: [{ code: 'ADMIN', name: '管理员' }],
  scopes: [{ type: 'ORG', orgId: '0f1f2f3f-1111-4a2b-8c3d-000000000001', deptId: null }],
  allowedActions: ['iam_role:manage', 'iam_role:read', 'iam_user:manage', 'iam_user:read'],
};

/** 无 IAM 管理写动作的普通用户夹具。 */
export const applicantMeFixture: MeResponse = {
  user: {
    id: '1c9e1a3b-7f48-5c8a-8b4b-1f5f5f5f5f5f',
    subject: 'dev-applicant',
    displayName: '张申请',
    email: 'applicant@example.com',
    status: 'ACTIVE',
  },
  organizations: [],
  departments: [],
  roles: [{ code: 'APPLICANT', name: '申请人' }],
  scopes: [{ type: 'SELF', orgId: null, deptId: null }],
  allowedActions: [],
};

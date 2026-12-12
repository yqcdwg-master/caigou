import type {
  IamUserDetail,
  IamUserListResponse,
  IamUserSummary,
} from '../../shared/api/iamUsers';

export const iamUserSummaryFixture: IamUserSummary = {
  id: '2d0f2b4c-8a59-6d9b-9c5c-2f6f6f6f6f6f',
  displayName: '王采购',
  email: 'buyer@example.com',
  status: 'ACTIVE',
  roles: ['BUYER'],
  orgIds: ['0f1f2f3f-1111-4a2b-8c3d-000000000001'],
  deptIds: [],
};

export const iamUserSummaryDisabledFixture: IamUserSummary = {
  id: '3e1a3c5d-9b6a-7eac-ad6d-3f7f7f7f7f7f',
  displayName: '停用用户',
  email: 'disabled@example.com',
  status: 'DISABLED',
  roles: ['APPLICANT'],
  orgIds: ['0f1f2f3f-1111-4a2b-8c3d-000000000001'],
  deptIds: ['4f2b4d6e-ac7b-8fbd-be7e-4f8f8f8f8f8f'],
};

export const iamUserListFixture: IamUserListResponse = {
  data: [iamUserSummaryFixture, iamUserSummaryDisabledFixture],
  page: {
    number: 0,
    size: 20,
    totalElements: 2,
    totalPages: 1,
  },
};

/** 第二页夹具，用于验证分页参数与 UI。 */
export const iamUserSecondPageFixture: IamUserListResponse = {
  data: [
    {
      ...iamUserSummaryFixture,
      id: '5a3c5e7f-bd8c-9ace-cf8f-5a9a9a9a9a9a',
      displayName: '钱审计',
      email: 'auditor@example.com',
      roles: ['AUDITOR'],
    },
  ],
  page: {
    number: 1,
    size: 1,
    totalElements: 2,
    totalPages: 2,
  },
};

export const iamUserDetailFixture: IamUserDetail = {
  id: iamUserSummaryFixture.id,
  subject: 'dev-buyer',
  displayName: '王采购',
  email: 'buyer@example.com',
  status: 'ACTIVE',
  createdAt: '2026-12-12T10:30:00+08:00',
  updatedAt: '2026-12-12T10:30:00+08:00',
  assignments: [
    {
      roleCode: 'BUYER',
      roleName: '采购员',
      scopeType: 'ORG',
      orgId: '0f1f2f3f-1111-4a2b-8c3d-000000000001',
      orgCode: 'ORG-HQ',
      deptId: null,
      deptCode: null,
      status: 'ACTIVE',
    },
  ],
};

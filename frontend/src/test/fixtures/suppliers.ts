import type {
  SupplierDetail,
  SupplierImportResult,
  SupplierListResponse,
  SupplierSummary,
} from '../../shared/api/suppliers';

const ORG_ID = '0f1f2f3f-1111-4a2b-8c3d-000000000001';

export const supplierActiveFixture: SupplierSummary = {
  id: '11111111-1111-4111-8111-111111111111',
  externalId: 'EXT-0001',
  code: 'SUP-0001',
  name: '华东示例供应商',
  unifiedCreditCode: '91310000XXXXXXXXXX',
  status: 'ACTIVE',
  syncedAt: '2026-12-12T10:30:00+08:00',
  updatedAt: '2026-12-12T10:30:05+08:00',
  version: 3,
};

export const supplierInactiveFixture: SupplierSummary = {
  id: '22222222-2222-4222-8222-222222222222',
  externalId: 'EXT-0002',
  code: 'SUP-0002',
  name: '停用示例供应商',
  unifiedCreditCode: null,
  status: 'INACTIVE',
  syncedAt: '2026-12-11T09:00:00+08:00',
  updatedAt: '2026-12-11T09:00:00+08:00',
  version: 1,
};

export const supplierBlacklistedFixture: SupplierSummary = {
  id: '33333333-3333-4333-8333-333333333333',
  externalId: 'EXT-0003',
  code: 'SUP-0003',
  name: '黑名单示例供应商',
  unifiedCreditCode: '91310000YYYYYYYYYY',
  status: 'BLACKLISTED',
  syncedAt: '2026-12-10T08:00:00+08:00',
  updatedAt: '2026-12-10T08:00:00+08:00',
  version: 2,
};

export const supplierListFixture: SupplierListResponse = {
  data: [supplierActiveFixture, supplierInactiveFixture, supplierBlacklistedFixture],
  page: { number: 0, size: 20, totalElements: 3, totalPages: 1 },
};

export const supplierDetailFixture: SupplierDetail = {
  ...supplierActiveFixture,
  contacts: [
    {
      id: '44444444-4444-4444-8444-444444444444',
      name: '张三',
      email: 'zhang@example.com',
      phone: '13800000000',
      isPrimary: true,
    },
    {
      id: '55555555-5555-4555-8555-555555555555',
      name: '李四',
      email: null,
      phone: '13900000000',
      isPrimary: false,
    },
  ],
  createdAt: '2026-12-01T09:00:00+08:00',
};

export const supplierBlacklistedDetailFixture: SupplierDetail = {
  ...supplierBlacklistedFixture,
  contacts: [],
  createdAt: '2026-12-01T09:00:00+08:00',
};

export const supplierImportResultFixture: SupplierImportResult = {
  batchId: '66666666-6666-4666-8666-666666666666',
  imported: 2,
  updated: 1,
  skippedStale: 0,
  warnings: ['第 3 行（EXT-0003）：供应商无主联系人'],
};

export const supplierImportDraft = {
  syncedAt: '2026-12-12T10:30:00+08:00',
  suppliers: [
    {
      externalId: 'EXT-0001',
      code: 'SUP-0001',
      name: '华东示例供应商',
      status: 'ACTIVE',
      contacts: [
        { name: '张三', email: 'zhang@example.com', isPrimary: true },
      ],
    },
    {
      externalId: 'EXT-0004',
      code: 'SUP-0004',
      name: '新增示例供应商',
      status: 'INACTIVE',
    },
  ],
};

export const supplierOrgIdFixture = ORG_ID;

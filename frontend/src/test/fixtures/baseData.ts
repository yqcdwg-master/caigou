import type { BaseDataRecord } from '../../shared/api/baseData';

const ORG_ID = '0f1f2f3f-1111-4a2b-8c3d-000000000001';

export const categoryActiveFixture: BaseDataRecord = {
  id: 'a1111111-1111-4111-8111-111111111111',
  orgId: ORG_ID,
  orgCode: 'ORG-HQ',
  orgName: '总部',
  code: 'IT-HARDWARE',
  name: 'IT 硬件',
  goodsOrService: 'GOODS',
  status: 'ACTIVE',
  version: 1,
  createdAt: '2026-12-12T09:00:00+08:00',
  updatedAt: '2026-12-12T09:00:00+08:00',
};

export const categoryInactiveFixture: BaseDataRecord = {
  ...categoryActiveFixture,
  id: 'a2222222-2222-4222-8222-222222222222',
  code: 'IT-SERVICE',
  name: 'IT 服务',
  goodsOrService: 'SERVICE',
  status: 'INACTIVE',
  version: 2,
};

export const uomActiveFixture: BaseDataRecord = {
  id: 'b1111111-1111-4111-8111-111111111111',
  code: 'PCS',
  name: '件',
  precision: 0,
  status: 'ACTIVE',
  version: 1,
  createdAt: '2026-12-12T09:00:00+08:00',
  updatedAt: '2026-12-12T09:00:00+08:00',
};

export const uomInactiveFixture: BaseDataRecord = {
  ...uomActiveFixture,
  id: 'b2222222-2222-4222-8222-222222222222',
  code: 'KG',
  name: '千克',
  precision: 3,
  status: 'INACTIVE',
  version: 1,
};

export const currencyCnyFixture: BaseDataRecord = {
  id: 'c1111111-1111-4111-8111-111111111111',
  code: 'CNY',
  name: '人民币',
  minorUnit: 2,
  status: 'ACTIVE',
  version: 1,
  createdAt: '2026-12-12T09:00:00+08:00',
  updatedAt: '2026-12-12T09:00:00+08:00',
};

export const currencyUsdFixture: BaseDataRecord = {
  ...currencyCnyFixture,
  id: 'c2222222-2222-4222-8222-222222222222',
  code: 'USD',
  name: '美元',
  minorUnit: 2,
};

export const currencyInactiveFixture: BaseDataRecord = {
  ...currencyCnyFixture,
  id: 'c3333333-3333-4333-8333-333333333333',
  code: 'EUR',
  name: '欧元',
  status: 'INACTIVE',
};

export const deliveryLocationFixture: BaseDataRecord = {
  id: 'd1111111-1111-4111-8111-111111111111',
  orgId: ORG_ID,
  orgCode: 'ORG-HQ',
  orgName: '总部',
  code: 'LOC-HQ',
  name: '总部仓库',
  address: '上海市浦东新区示例路 1 号',
  status: 'ACTIVE',
  version: 1,
  createdAt: '2026-12-12T09:00:00+08:00',
  updatedAt: '2026-12-12T09:00:00+08:00',
};

export const baseDataFixtures = {
  categories: [categoryActiveFixture, categoryInactiveFixture],
  uoms: [uomActiveFixture, uomInactiveFixture],
  currencies: [currencyCnyFixture, currencyUsdFixture, currencyInactiveFixture],
  'delivery-locations': [deliveryLocationFixture],
} as const;

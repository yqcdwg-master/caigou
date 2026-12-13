import type { SupplierStatus } from '../api/suppliers';

/** 状态文字必须明确表达风险，不能只依赖颜色。 */
export const SUPPLIER_STATUS_TEXT: Record<SupplierStatus, string> = {
  ACTIVE: '启用',
  INACTIVE: '停用（不得用于新邀请）',
  BLACKLISTED: '黑名单（不得邀请和授标）',
};

/** 服务端新增未知状态时原样展示，避免静默当作启用。 */
export function supplierStatusText(status: string): string {
  return SUPPLIER_STATUS_TEXT[status as SupplierStatus] ?? status;
}

export function supplierStatusColor(status: string): string {
  switch (status) {
    case 'ACTIVE':
      return 'green';
    case 'INACTIVE':
      return 'orange';
    case 'BLACKLISTED':
      return 'red';
    default:
      return 'default';
  }
}

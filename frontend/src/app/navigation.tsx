import type { AllowedAction } from '../shared/permissions/allowedActions';

export interface NavigationItem {
  key: string;
  label: string;
  /** 缺少该动作时不展示菜单；缺省表示无需动作门禁。 */
  requiredAction?: AllowedAction;
}

export const navigationItems: readonly NavigationItem[] = [
  { key: '/', label: '概览' },
  { key: '/system/health', label: '系统状态' },
  { key: '/base/suppliers', label: '供应商', requiredAction: 'supplier:read' },
  { key: '/base/data/categories', label: '采购类别', requiredAction: 'base_data:read' },
  { key: '/base/data/uoms', label: '计量单位', requiredAction: 'base_data:read' },
  { key: '/base/data/currencies', label: '币种', requiredAction: 'base_data:read' },
  {
    key: '/base/data/delivery-locations',
    label: '交付地点',
    requiredAction: 'base_data:read',
  },
  { key: '/base/fx-rates', label: '手工汇率', requiredAction: 'fx_rate:read' },
  { key: '/audit/events', label: '审计记录', requiredAction: 'audit:read' },
  { key: '/iam/users', label: 'IAM 用户' },
];

/** 选中项优先精确匹配，其次匹配最长路径前缀（例如导入页高亮供应商）。 */
export function getSelectedNavigationKey(pathname: string): string {
  const exact = navigationItems.find((item) => item.key === pathname);
  if (exact) {
    return exact.key;
  }
  const nested = navigationItems
    .filter((item) => item.key !== '/' && pathname.startsWith(`${item.key}/`))
    .sort((left, right) => right.key.length - left.key.length)[0];
  return nested?.key ?? '';
}

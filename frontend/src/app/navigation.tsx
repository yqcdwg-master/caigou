export interface NavigationItem {
  key: string;
  label: string;
}

export const navigationItems: readonly NavigationItem[] = [
  { key: '/', label: '概览' },
  { key: '/system/health', label: '系统状态' },
  { key: '/iam/users', label: 'IAM 用户' },
];

export function getSelectedNavigationKey(pathname: string): string {
  return navigationItems.find((item) => item.key === pathname)?.key ?? '';
}

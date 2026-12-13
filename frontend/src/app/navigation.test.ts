import { describe, expect, it } from 'vitest';
import { getSelectedNavigationKey } from './navigation';

describe('getSelectedNavigationKey', () => {
  it('精确匹配优先', () => {
    expect(getSelectedNavigationKey('/base/fx-rates')).toBe('/base/fx-rates');
  });

  it('嵌套导入页高亮供应商菜单', () => {
    expect(getSelectedNavigationKey('/base/suppliers/import')).toBe('/base/suppliers');
  });

  it('未知路径不选中任何菜单', () => {
    expect(getSelectedNavigationKey('/unknown')).toBe('');
  });
});

import { describe, expect, it } from 'vitest';
import { isActionAllowed } from './allowedActions';

describe('isActionAllowed', () => {
  it('允许集合中存在的动作', () => {
    expect(isActionAllowed(['demo:action', 'demo:other'], 'demo:action')).toBe(true);
  });

  it('不允许集合中不存在的动作', () => {
    expect(isActionAllowed(['demo:action'], 'demo:delete')).toBe(false);
  });

  it('空集合不允许任何动作', () => {
    expect(isActionAllowed([], 'demo:action')).toBe(false);
  });

  it('集合中存在重复项时不影响判断', () => {
    expect(isActionAllowed(['demo:action', 'demo:action'], 'demo:action')).toBe(true);
    expect(isActionAllowed(['demo:action', 'demo:action'], 'demo:other')).toBe(false);
  });
});

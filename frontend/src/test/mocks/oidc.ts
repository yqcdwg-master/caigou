/**
 * OIDC 会话 mock。
 *
 * 页面测试通过：
 *   vi.mock('.../AuthProvider', () => import('.../test/mocks/oidc'))
 * 将项目会话层替换为可编程 mock，避免真实 Dex、浏览器跳转或网络请求。
 *
 * 该 mock 同时暴露 `useSession` 与 `AuthProvider` 两个导出，
 * 以完整替代 `src/app/auth/AuthProvider.tsx` 的运行时模块。
 */

import { vi } from 'vitest';
import type { ReactNode } from 'react';
import type {
  LoginResult,
  SessionContextValue,
  SessionUser,
} from '../../app/auth/AuthProvider';

export const defaultSessionUser: SessionUser = {
  subject: 'dev-admin',
  name: '管理员',
  email: 'admin@example.com',
};

export function createMockSession(
  overrides: Partial<SessionContextValue> = {},
): SessionContextValue {
  return {
    isAuthenticated: false,
    isLoading: false,
    isPrincipalLoading: false,
    user: null,
    principal: null,
    allowedActions: [],
    login: vi.fn(async () => undefined),
    completeLogin: vi.fn(async (): Promise<LoginResult> => ({ returnTo: '/' })),
    logout: vi.fn(async () => undefined),
    ...overrides,
  };
}

let currentSession: SessionContextValue = createMockSession();

/** 设置当前 mock 会话；返回同一对象便于断言 mock 调用。 */
export function setMockSession(
  overrides: Partial<SessionContextValue> = {},
): SessionContextValue {
  currentSession = createMockSession(overrides);
  return currentSession;
}

export function resetMockSession(): void {
  currentSession = createMockSession();
}

export function useSession(): SessionContextValue {
  return currentSession;
}

/** 供测试跨页面复用；实际渲染中由真实 `AuthProvider` 提供。 */
export function AuthProvider({ children }: { children: ReactNode }): ReactNode {
  return children;
}

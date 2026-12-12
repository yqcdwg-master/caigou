/* eslint-disable react-refresh/only-export-components -- Provider 文件同时导出 useSession，供业务组件读取会话。 */
/**
 * OIDC 会话接入。
 *
 * - 使用 `react-oidc-context` 的 `AuthProvider` 管理 OIDC 状态；
 * - 通过项目 `useSession()` 暴露极小会话模型，业务组件不接触 SDK 类型；
 * - 同步令牌到不依赖 React 的 `tokenProvider`；
 * - `skipSigninCallback` 让 `/auth/callback` 页面显式完成回调，避免重复消费 state。
 */

import { createContext, useCallback, useContext, useEffect, useMemo } from 'react';
import type { ReactNode } from 'react';
import { AuthProvider as OidcAuthProvider, useAuth } from 'react-oidc-context';
import type { User } from 'oidc-client-ts';
import { getAuthManager } from './authConfig';
import { clearSession, sanitizeReturnTo } from './session';
import { clearTokenUser, setTokenUser } from '../../shared/auth/tokenProvider';

export interface SessionUser {
  subject: string;
  name: string;
  email: string;
}

export interface LoginResult {
  /** 已经过安全校验的站内跳转地址。 */
  returnTo: string;
}

export interface SessionContextValue {
  isAuthenticated: boolean;
  isLoading: boolean;
  user: SessionUser | null;
  /** 发起 Authorization Code + PKCE 登录，state 保存安全 returnTo。 */
  login: (returnTo?: string) => Promise<void>;
  /** 在 callback 页完成 OIDC 回调，返回安全 returnTo。 */
  completeLogin: () => Promise<LoginResult>;
}

const SessionContext = createContext<SessionContextValue | undefined>(undefined);

function readProfileString(profile: Record<string, unknown>, key: string): string {
  const value = profile[key];
  return typeof value === 'string' ? value : '';
}

function toSessionUser(user: User | null | undefined): SessionUser | null {
  if (!user) {
    return null;
  }
  const profile = (user.profile ?? {}) as Record<string, unknown>;
  const subject = readProfileString(profile, 'sub');
  const name =
    readProfileString(profile, 'name') ||
    readProfileString(profile, 'preferred_username') ||
    subject;
  return {
    subject,
    name,
    email: readProfileString(profile, 'email'),
  };
}

function SessionBridge({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const manager = getAuthManager();

  // 渲染期写入，保证子组件首个请求在 effect 之前也能拿到令牌。
  setTokenUser(auth.user);

  useEffect(() => {
    setTokenUser(auth.user);
    return () => {
      clearTokenUser();
    };
  }, [auth.user]);

  // 刷新失败（无 refresh token 或 IdP 拒绝）时清理会话，由上层引导重新登录。
  useEffect(() => {
    const handleSilentRenewError = () => {
      clearSession();
    };
    auth.events.addSilentRenewError(handleSilentRenewError);
    return () => {
      auth.events.removeSilentRenewError(handleSilentRenewError);
    };
  }, [auth.events]);

  const login = useCallback(
    async (returnTo: string = '/') => {
      await auth.signinRedirect({ state: sanitizeReturnTo(returnTo) });
    },
    [auth],
  );

  const completeLogin = useCallback(async (): Promise<LoginResult> => {
    const user = await manager.signinRedirectCallback();
    setTokenUser(user);
    return { returnTo: sanitizeReturnTo(user.state) };
  }, [manager]);

  const value = useMemo<SessionContextValue>(
    () => ({
      isAuthenticated: auth.isAuthenticated,
      isLoading: auth.isLoading,
      user: toSessionUser(auth.user),
      login,
      completeLogin,
    }),
    [auth.isAuthenticated, auth.isLoading, auth.user, login, completeLogin],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const manager = getAuthManager();
  return (
    <OidcAuthProvider userManager={manager} skipSigninCallback>
      <SessionBridge>{children}</SessionBridge>
    </OidcAuthProvider>
  );
}

/** 业务组件读取项目会话的唯一入口。 */
export function useSession(): SessionContextValue {
  const context = useContext(SessionContext);
  if (!context) {
    throw new Error('useSession 必须在 AuthProvider 内使用');
  }
  return context;
}

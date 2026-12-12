/* eslint-disable react-refresh/only-export-components -- Provider 文件同时导出 useSession，供业务组件读取会话。 */
/**
 * OIDC 会话接入。
 *
 * - 使用 `react-oidc-context` 的 `AuthProvider` 管理 OIDC 状态；
 * - 通过项目 `useSession()` 暴露极小会话模型，业务组件不接触 SDK 类型；
 * - 同步令牌到不依赖 React 的 `tokenProvider`；
 * - `skipSigninCallback` 让 `/auth/callback` 页面显式完成回调，避免重复消费 state；
 * - 已认证时通过 TanStack Query 读取 `GET /me`，向页面暴露 `principal` 与 `allowedActions`。
 */

import { createContext, useCallback, useContext, useEffect, useMemo, useRef } from 'react';
import type { ReactNode } from 'react';
import { AuthProvider as OidcAuthProvider, useAuth } from 'react-oidc-context';
import type { User } from 'oidc-client-ts';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { getAuthManager } from './authConfig';
import { clearSession, sanitizeReturnTo } from './session';
import { clearTokenUser, setTokenUser } from '../../shared/auth/tokenProvider';
import { getMe } from '../../shared/api/me';
import type { MeResponse } from '../../shared/api/me';
import type { ApiError } from '../../shared/api/types';
import type { AllowedAction } from '../../shared/permissions/allowedActions';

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
  /** OIDC 会话初始化中。 */
  isLoading: boolean;
  /** 已认证但 `/me` 尚未返回。 */
  isPrincipalLoading: boolean;
  /** OIDC profile 派生的最小用户信息，`/me` 未就绪时的兜底展示。 */
  user: SessionUser | null;
  /** `GET /me` 结果；未认证或失败时为 null。 */
  principal: MeResponse | null;
  /** 服务端返回的动作集合，仅用于展示层。 */
  allowedActions: readonly AllowedAction[];
  /** 发起 Authorization Code + PKCE 登录，state 保存安全 returnTo。 */
  login: (returnTo?: string) => Promise<void>;
  /** 在 callback 页完成 OIDC 回调，返回安全 returnTo。 */
  completeLogin: () => Promise<LoginResult>;
  /** 清理本地 OIDC 会话与 `/me` 缓存；Dex 不提供 RP-initiated logout。 */
  logout: () => Promise<void>;
}

const SessionContext = createContext<SessionContextValue | undefined>(undefined);

/** 账号级 403：令牌有效但系统不可用，必须清理本地会话。 */
const SESSION_TERMINAL_CODES = new Set(['USER_DISABLED', 'USER_NOT_PROVISIONED']);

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
  const queryClient = useQueryClient();
  const manager = getAuthManager();

  // 渲染期写入，保证子组件首个请求在 effect 之前也能拿到令牌。
  setTokenUser(auth.user);

  useEffect(() => {
    setTokenUser(auth.user);
    return () => {
      clearTokenUser();
    };
  }, [auth.user]);

  const meQuery = useQuery<MeResponse, ApiError>({
    queryKey: ['me'],
    queryFn: getMe,
    enabled: auth.isAuthenticated,
    retry: false,
    staleTime: 60_000,
  });

  // 认证会话由已认证变为未认证时清空全部查询缓存：覆盖退出、401、
  // USER_DISABLED / USER_NOT_PROVISIONED，避免同标签页换账号后短暂展示上一账号数据。
  // 用 ref 记录上一状态，首次挂载与正常登录（false → true）不会触发清理，也不会形成循环。
  const wasAuthenticatedRef = useRef(auth.isAuthenticated);
  useEffect(() => {
    const wasAuthenticated = wasAuthenticatedRef.current;
    wasAuthenticatedRef.current = auth.isAuthenticated;
    if (wasAuthenticated && !auth.isAuthenticated) {
      queryClient.clear();
    }
  }, [auth.isAuthenticated, queryClient]);

  // 账号被停用或未开通：清理会话，交由路由守卫引导到登录页。
  useEffect(() => {
    const code = meQuery.error?.code;
    if (code && SESSION_TERMINAL_CODES.has(code)) {
      clearSession();
    }
  }, [meQuery.error]);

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

  const logout = useCallback(async (): Promise<void> => {
    // 立即清理本地令牌、sessionStorage 中的 OIDC 条目与全部查询缓存，
    // 不等待下降沿 effect；随后通知 SDK 卸载用户，确保 React 会话状态同步失效。
    clearSession();
    queryClient.clear();
    try {
      await auth.removeUser();
    } catch {
      // 存储已在 clearSession 中清理；移除失败不阻塞退出。
    }
  }, [auth, queryClient]);

  const principal = meQuery.data ?? null;
  const allowedActions = useMemo<readonly AllowedAction[]>(
    () => principal?.allowedActions ?? [],
    [principal],
  );

  const value = useMemo<SessionContextValue>(
    () => ({
      isAuthenticated: auth.isAuthenticated,
      isLoading: auth.isLoading,
      isPrincipalLoading: auth.isAuthenticated && meQuery.isPending,
      user: toSessionUser(auth.user),
      principal,
      allowedActions,
      login,
      completeLogin,
      logout,
    }),
    [
      auth.isAuthenticated,
      auth.isLoading,
      auth.user,
      meQuery.isPending,
      principal,
      allowedActions,
      login,
      completeLogin,
      logout,
    ],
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

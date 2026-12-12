/**
 * OIDC 配置：从 `VITE_OIDC_*` 环境变量读取，使用 Authorization Code + PKCE。
 *
 * 安全约束：
 * - public client，无 client secret；
 * - `response_type=code` + S256 PKCE（`disablePKCE=false`），禁止隐式流；
 * - 用户与交互状态存入 `sessionStorage`，禁止 `localStorage`；
 * - 不配置 `silent_redirect_uri`/`monitorSession`，不使用隐藏 iframe；
 *   续期由 refresh token 完成，失败或无 refresh token 时由上层清理会话并重新登录。
 */

import { UserManager, WebStorageStateStore } from 'oidc-client-ts';
import type { UserManagerSettings } from 'oidc-client-ts';

export const DEFAULT_OIDC_AUTHORITY = 'http://localhost:5556/dex';
export const DEFAULT_OIDC_CLIENT_ID = 'caigou-web';
export const DEFAULT_OIDC_REDIRECT_URI = 'http://localhost:5173/auth/callback';
export const DEFAULT_OIDC_SCOPE = 'openid profile email offline_access federated:id';
export const DEFAULT_OIDC_TOKEN_KIND = 'id_token';

export interface OidcEnvConfig {
  authority: string;
  clientId: string;
  redirectUri: string;
  scope: string;
  tokenKind: string;
  postLogoutRedirectUri: string;
}

function readEnvString(value: unknown, fallback: string): string {
  return typeof value === 'string' && value.trim() !== '' ? value.trim() : fallback;
}

/** 读取并规范化 OIDC 环境变量（每次调用都重新读取，便于测试注入）。 */
export function getOidcEnv(): OidcEnvConfig {
  const env = import.meta.env;
  return {
    authority: readEnvString(env.VITE_OIDC_AUTHORITY, DEFAULT_OIDC_AUTHORITY),
    clientId: readEnvString(env.VITE_OIDC_CLIENT_ID, DEFAULT_OIDC_CLIENT_ID),
    redirectUri: readEnvString(env.VITE_OIDC_REDIRECT_URI, DEFAULT_OIDC_REDIRECT_URI),
    scope: readEnvString(env.VITE_OIDC_SCOPE, DEFAULT_OIDC_SCOPE),
    tokenKind: readEnvString(env.VITE_OIDC_TOKEN_KIND, DEFAULT_OIDC_TOKEN_KIND),
    postLogoutRedirectUri: readEnvString(env.VITE_OIDC_POST_LOGOUT_REDIRECT_URI, ''),
  };
}

function createSessionStorage(): WebStorageStateStore {
  return new WebStorageStateStore({ store: window.sessionStorage });
}

/** 构建 oidc-client-ts `UserManagerSettings`。 */
export function createOidcConfig(): UserManagerSettings {
  const env = getOidcEnv();
  const settings: UserManagerSettings = {
    authority: env.authority,
    client_id: env.clientId,
    redirect_uri: env.redirectUri,
    response_type: 'code',
    response_mode: 'query',
    scope: env.scope,
    // PKCE：oidc-client-ts 在 response_type=code 且 disablePKCE=false 时自动发送
    // code_challenge + code_challenge_method=S256。
    disablePKCE: false,
    // 用户与 state 均使用 sessionStorage；默认 stateStore 为 localStorage，必须覆盖。
    userStore: createSessionStorage(),
    stateStore: createSessionStorage(),
    // 续期使用 refresh token；不配置 silent_redirect_uri 以避免隐藏 iframe。
    automaticSilentRenew: true,
    monitorSession: false,
    loadUserInfo: false,
  };

  if (env.postLogoutRedirectUri !== '') {
    settings.post_logout_redirect_uri = env.postLogoutRedirectUri;
  }

  return settings;
}

let authManager: UserManager | undefined;

/** 进程内单例 `UserManager`，由 `AuthProvider` 与 callback 页共享。 */
export function getAuthManager(): UserManager {
  if (!authManager) {
    authManager = new UserManager(createOidcConfig());
  }
  return authManager;
}

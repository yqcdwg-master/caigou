/**
 * 不依赖 React 的当前用户令牌提供者。
 *
 * - 由 `app/auth` 在用户加载/卸载时写入或清理。
 * - `shared/api/client.ts` 在每次请求时同步读取，用于注入 `Authorization: Bearer`。
 * - 令牌种类由 `VITE_OIDC_TOKEN_KIND` 决定：`id_token`（开发 Dex）或 access token（生产）。
 */

export type OidcTokenKind = 'id_token' | 'access_token';

/** 仅保留注入所需的最小字段，避免泄漏完整 OIDC `User` 类型。 */
export interface TokenUser {
  id_token?: string;
  access_token?: string;
  expired?: boolean;
}

export const DEFAULT_TOKEN_KIND: OidcTokenKind = 'id_token';

let currentUser: TokenUser | null = null;

/** 读取令牌种类；`access*` 一律视为 access token，其余回退为 `id_token`。 */
export function getTokenKind(): OidcTokenKind {
  const raw = import.meta.env.VITE_OIDC_TOKEN_KIND;
  if (typeof raw === 'string') {
    const value = raw.trim().toLowerCase();
    if (value === 'access_token' || value === 'access_token_jwt' || value === 'access') {
      return 'access_token';
    }
  }
  return DEFAULT_TOKEN_KIND;
}

/** 设置当前用户令牌（写入内存，不持久化）。 */
export function setTokenUser(user: TokenUser | null | undefined): void {
  currentUser = user
    ? { id_token: user.id_token, access_token: user.access_token, expired: user.expired }
    : null;
}

/** 清理内存中的令牌，例如 401 或退出后。 */
export function clearTokenUser(): void {
  currentUser = null;
}

/**
 * 同步读取当前应发送的令牌。
 * 过期或空白令牌返回 `undefined`，避免发送已知无效凭证。
 */
export function getAuthToken(): string | undefined {
  if (!currentUser || currentUser.expired === true) {
    return undefined;
  }
  const token =
    getTokenKind() === 'id_token' ? currentUser.id_token : currentUser.access_token;
  return typeof token === 'string' && token.trim() !== '' ? token : undefined;
}

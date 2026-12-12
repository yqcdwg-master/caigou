/**
 * 会话清理与 returnTo 安全校验。
 *
 * 除同步失效 OIDC `UserManager` 单例状态外，不依赖 React 或路由；
 * 可被 `shared/api/client.ts` 在 401 时复用。
 */

import { clearTokenUser } from '../../shared/auth/tokenProvider';
import { getAuthManager } from './authConfig';

/** oidc-client-ts 默认存储前缀，user/state 均以 `oidc.` 开头。 */
export const OIDC_STORAGE_PREFIX = 'oidc.';

const SAFE_FALLBACK = '/';

/**
 * 校验登录后跳转地址。
 *
 * 仅允许站内绝对路径（以单个 `/` 开头），拒绝：
 * - 外部 URL（`https://...`、`javascript:...` 等）
 * - 协议相对地址 `//evil.com`
 * - 反斜杠变体 `/\evil.com`（浏览器可能当作 `//`）
 * - 控制字符
 */
export function sanitizeReturnTo(raw: unknown): string {
  if (typeof raw !== 'string') {
    return SAFE_FALLBACK;
  }

  const value = raw.trim();
  if (value === '') {
    return SAFE_FALLBACK;
  }

  if (!value.startsWith('/')) {
    return SAFE_FALLBACK;
  }

  if (value.startsWith('//') || value.startsWith('/\\')) {
    return SAFE_FALLBACK;
  }

  // eslint-disable-next-line no-control-regex
  if (/[\u0000-\u001f\u007f]/.test(value)) {
    return SAFE_FALLBACK;
  }

  // 防止编码绕过，例如 `/%2f%2fevil.com`。
  try {
    const decoded = decodeURIComponent(value);
    if (
      decoded.startsWith('//') ||
      decoded.startsWith('/\\') ||
      // eslint-disable-next-line no-control-regex
      /[\u0000-\u001f\u007f]/.test(decoded)
    ) {
      return SAFE_FALLBACK;
    }
  } catch {
    return SAFE_FALLBACK;
  }

  return value;
}

/** 从 oidc-client-ts 返回的 `user.state` 或路由状态中读取安全 returnTo。 */
export function resolveReturnTo(raw: unknown): string {
  return sanitizeReturnTo(raw);
}

function clearOidcStorage(storage: Storage | undefined): void {
  if (!storage) {
    return;
  }

  const removable: string[] = [];
  for (let index = 0; index < storage.length; index += 1) {
    const key = storage.key(index);
    if (key && key.startsWith(OIDC_STORAGE_PREFIX)) {
      removable.push(key);
    }
  }
  removable.forEach((key) => storage.removeItem(key));
}

/**
 * 清理 OIDC 会话：
 * - 移除内存中的 API 令牌；
 * - 移除 sessionStorage 中以 `oidc.` 开头的用户/state 条目；
 * - 通知 `UserManager` 移除用户，令 React 会话状态同步失效（失败不阻塞）。
 *
 * 不写入也不清理 localStorage，因为本应用禁止在其中保存令牌或 OIDC 状态。
 */
export function clearSession(): void {
  clearTokenUser();

  if (typeof window === 'undefined') {
    return;
  }
  clearOidcStorage(window.sessionStorage);

  try {
    void getAuthManager()
      .removeUser()
      .catch(() => undefined);
  } catch {
    // 缺少 OIDC 配置等场景下忽略；存储已在上方清理。
  }
}

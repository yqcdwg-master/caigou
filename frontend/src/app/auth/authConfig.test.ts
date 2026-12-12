import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  createOidcConfig,
  DEFAULT_OIDC_AUTHORITY,
  DEFAULT_OIDC_CLIENT_ID,
  DEFAULT_OIDC_REDIRECT_URI,
  DEFAULT_OIDC_SCOPE,
  getOidcEnv,
} from './authConfig';

beforeEach(() => {
  window.sessionStorage.clear();
  window.localStorage.clear();
});

afterEach(() => {
  vi.unstubAllEnvs();
  window.sessionStorage.clear();
  window.localStorage.clear();
});

describe('getOidcEnv', () => {
  it('无环境变量时回退开发默认值', () => {
    const env = getOidcEnv();
    expect(env.authority).toBe(DEFAULT_OIDC_AUTHORITY);
    expect(env.clientId).toBe(DEFAULT_OIDC_CLIENT_ID);
    expect(env.redirectUri).toBe(DEFAULT_OIDC_REDIRECT_URI);
    expect(env.scope).toBe(DEFAULT_OIDC_SCOPE);
    expect(env.scope).toContain('federated:id');
    expect(env.tokenKind).toBe('id_token');
    expect(env.postLogoutRedirectUri).toBe('');
  });

  it('读取 VITE_OIDC_* 覆盖值', () => {
    vi.stubEnv('VITE_OIDC_AUTHORITY', 'https://idp.example.com');
    vi.stubEnv('VITE_OIDC_CLIENT_ID', 'caigou-web-prod');
    vi.stubEnv('VITE_OIDC_REDIRECT_URI', 'https://app.example.com/auth/callback');
    vi.stubEnv('VITE_OIDC_SCOPE', 'openid profile email');
    vi.stubEnv('VITE_OIDC_TOKEN_KIND', 'access_token');
    vi.stubEnv('VITE_OIDC_POST_LOGOUT_REDIRECT_URI', 'https://app.example.com/login');

    const env = getOidcEnv();
    expect(env.authority).toBe('https://idp.example.com');
    expect(env.clientId).toBe('caigou-web-prod');
    expect(env.redirectUri).toBe('https://app.example.com/auth/callback');
    expect(env.scope).toBe('openid profile email');
    expect(env.tokenKind).toBe('access_token');
    expect(env.postLogoutRedirectUri).toBe('https://app.example.com/login');
  });
});

describe('createOidcConfig', () => {
  it('使用 Authorization Code + PKCE，public client，无 secret', () => {
    const config = createOidcConfig();

    expect(config.authority).toBe(DEFAULT_OIDC_AUTHORITY);
    expect(config.client_id).toBe(DEFAULT_OIDC_CLIENT_ID);
    expect(config.redirect_uri).toBe(DEFAULT_OIDC_REDIRECT_URI);
    // 显式 code 流，禁止隐式流。
    expect(config.response_type).toBe('code');
    expect(config.response_mode).toBe('query');
    // disablePKCE=false 时 oidc-client-ts 自动附加 S256 code_challenge。
    expect(config.disablePKCE).toBe(false);
    // 不得携带 client secret。
    expect(config.client_secret).toBeUndefined();
  });

  it('不启用隐藏 iframe，续期走 refresh token', () => {
    const config = createOidcConfig();

    expect(config.automaticSilentRenew).toBe(true);
    expect(config.silent_redirect_uri).toBeUndefined();
    expect(config.monitorSession).toBe(false);
  });

  it('用户与 state 均写入 sessionStorage，localStorage 为空', async () => {
    const config = createOidcConfig();
    expect(config.userStore).toBeDefined();
    expect(config.stateStore).toBeDefined();

    await config.userStore?.set('user-entry', 'user-value');
    await config.stateStore?.set('state-entry', 'state-value');

    // WebStorageStateStore 默认前缀 oidc.
    expect(window.sessionStorage.getItem('oidc.user-entry')).toBe('user-value');
    expect(window.sessionStorage.getItem('oidc.state-entry')).toBe('state-value');
    expect(window.localStorage.length).toBe(0);
  });

  it('仅当配置了 post logout redirect 时才写入', () => {
    expect(createOidcConfig().post_logout_redirect_uri).toBeUndefined();

    vi.stubEnv('VITE_OIDC_POST_LOGOUT_REDIRECT_URI', 'http://localhost:5173/login');
    expect(createOidcConfig().post_logout_redirect_uri).toBe(
      'http://localhost:5173/login',
    );
  });
});

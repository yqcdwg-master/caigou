import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  clearTokenUser,
  getAuthToken,
  getTokenKind,
  setTokenUser,
} from './tokenProvider';

beforeEach(() => {
  clearTokenUser();
});

afterEach(() => {
  vi.unstubAllEnvs();
});

describe('getTokenKind', () => {
  it('默认使用 id_token', () => {
    expect(getTokenKind()).toBe('id_token');
  });

  it('VITE_OIDC_TOKEN_KIND=access_token 时使用 access token', () => {
    vi.stubEnv('VITE_OIDC_TOKEN_KIND', 'access_token');
    expect(getTokenKind()).toBe('access_token');
  });

  it('access_token_jwt 视为 access token', () => {
    vi.stubEnv('VITE_OIDC_TOKEN_KIND', 'access_token_jwt');
    expect(getTokenKind()).toBe('access_token');
  });

  it('未知值回退 id_token', () => {
    vi.stubEnv('VITE_OIDC_TOKEN_KIND', 'something-else');
    expect(getTokenKind()).toBe('id_token');
  });
});

describe('getAuthToken', () => {
  it('默认返回 id_token', () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    expect(getAuthToken()).toBe('id-token-value');
  });

  it('access token 模式下返回 access_token', () => {
    vi.stubEnv('VITE_OIDC_TOKEN_KIND', 'access_token');
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    expect(getAuthToken()).toBe('access-token-value');
  });

  it('未设置用户时返回 undefined', () => {
    expect(getAuthToken()).toBeUndefined();
  });

  it('清理后返回 undefined', () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    clearTokenUser();
    expect(getAuthToken()).toBeUndefined();
  });

  it('过期令牌返回 undefined', () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value', expired: true });
    expect(getAuthToken()).toBeUndefined();
  });

  it('空白令牌返回 undefined', () => {
    setTokenUser({ id_token: '   ', access_token: 'access-token-value' });
    expect(getAuthToken()).toBeUndefined();
  });
});

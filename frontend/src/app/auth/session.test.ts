import { beforeEach, describe, expect, it } from 'vitest';
import { clearSession, sanitizeReturnTo } from './session';
import { getAuthToken, setTokenUser } from '../../shared/auth/tokenProvider';

beforeEach(() => {
  window.sessionStorage.clear();
  window.localStorage.clear();
  setTokenUser(null);
});

describe('sanitizeReturnTo', () => {
  it('允许站内绝对路径', () => {
    expect(sanitizeReturnTo('/')).toBe('/');
    expect(sanitizeReturnTo('/system/health')).toBe('/system/health');
    expect(sanitizeReturnTo('/cases/123?tab=detail#top')).toBe('/cases/123?tab=detail#top');
  });

  it('空值和非字符串回退到 /', () => {
    expect(sanitizeReturnTo(undefined)).toBe('/');
    expect(sanitizeReturnTo(null)).toBe('/');
    expect(sanitizeReturnTo('')).toBe('/');
    expect(sanitizeReturnTo('   ')).toBe('/');
    expect(sanitizeReturnTo({ path: '/' })).toBe('/');
  });

  it('拒绝外部 URL 和非站内路径', () => {
    expect(sanitizeReturnTo('https://evil.example.com')).toBe('/');
    expect(sanitizeReturnTo('http://evil.example.com/path')).toBe('/');
    expect(sanitizeReturnTo('javascript:alert(1)')).toBe('/');
    expect(sanitizeReturnTo('system/health')).toBe('/');
  });

  it('拒绝协议相对和反斜杠变体', () => {
    expect(sanitizeReturnTo('//evil.example.com')).toBe('/');
    expect(sanitizeReturnTo('/\\evil.example.com')).toBe('/');
  });

  it('拒绝编码绕过', () => {
    expect(sanitizeReturnTo('/%2f%2fevil.example.com')).toBe('/');
    expect(sanitizeReturnTo('/%5Cevil.example.com')).toBe('/');
  });

  it('拒绝控制字符', () => {
    expect(sanitizeReturnTo('/path\nSet-Cookie: x')).toBe('/');
  });
});

describe('clearSession', () => {
  it('清理内存令牌与 sessionStorage 中的 oidc.* 条目', () => {
    setTokenUser({ id_token: 'id-token-value', access_token: 'access-token-value' });
    window.sessionStorage.setItem('oidc.user:http://localhost:5556/dex:caigou-web', 'user');
    window.sessionStorage.setItem('oidc.state-123', 'state');
    window.sessionStorage.setItem('unrelated', 'keep');

    clearSession();

    expect(getAuthToken()).toBeUndefined();
    expect(window.sessionStorage.getItem('oidc.user:http://localhost:5556/dex:caigou-web')).toBeNull();
    expect(window.sessionStorage.getItem('oidc.state-123')).toBeNull();
    expect(window.sessionStorage.getItem('unrelated')).toBe('keep');
    // 不写入 localStorage；本应用不在其中保存令牌或 OIDC 状态。
    expect(window.localStorage.length).toBe(0);
  });
});

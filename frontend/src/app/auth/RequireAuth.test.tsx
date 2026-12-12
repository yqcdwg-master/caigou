import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { RequireAuth } from './RequireAuth';

vi.mock('../auth/AuthProvider', () => import('../../test/mocks/oidc'));

beforeEach(() => {
  resetMockSession();
});

function LoginProbe() {
  const location = useLocation();
  const returnTo = new URLSearchParams(location.search).get('returnTo');
  return <div>登录页:{returnTo ?? ''}</div>;
}

function renderGuard(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/login" element={<LoginProbe />} />
        <Route
          path="/protected"
          element={
            <RequireAuth>
              <div>受保护内容</div>
            </RequireAuth>
          }
        />
        <Route
          path="/"
          element={
            <RequireAuth>
              <div>概览内容</div>
            </RequireAuth>
          }
        />
      </Routes>
    </MemoryRouter>,
  );
}

describe('RequireAuth', () => {
  it('未登录访问受保护路由跳转 /login 并保留完整 returnTo', async () => {
    setMockSession({ isAuthenticated: false });

    renderGuard('/protected?tab=1#section');

    expect(await screen.findByText('登录页:/protected?tab=1#section')).toBeInTheDocument();
  });

  it('未登录访问 / 时 returnTo 为 /', async () => {
    setMockSession({ isAuthenticated: false });

    renderGuard('/');

    expect(await screen.findByText('登录页:/')).toBeInTheDocument();
  });

  it('OIDC 初始化中展示 loading', () => {
    setMockSession({ isAuthenticated: false, isLoading: true });

    renderGuard('/protected');

    expect(screen.getByText('正在加载…')).toBeInTheDocument();
    expect(screen.queryByText('受保护内容')).not.toBeInTheDocument();
  });

  it('已认证但 /me 未返回时展示 loading', () => {
    setMockSession({ isAuthenticated: true, isPrincipalLoading: true });

    renderGuard('/protected');

    expect(screen.getByText('正在加载…')).toBeInTheDocument();
  });

  it('已登录渲染受保护内容', () => {
    setMockSession({
      isAuthenticated: true,
      user: { subject: 'dev-admin', name: '管理员', email: 'admin@example.com' },
    });

    renderGuard('/protected');

    expect(screen.getByText('受保护内容')).toBeInTheDocument();
  });
});

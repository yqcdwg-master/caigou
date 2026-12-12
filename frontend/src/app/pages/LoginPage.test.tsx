import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { LoginPage } from './LoginPage';

vi.mock('../auth/AuthProvider', () => import('../../test/mocks/oidc'));

beforeEach(() => {
  resetMockSession();
});

function renderLogin(initialEntry: string) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/system/health" element={<div>系统状态页</div>} />
        <Route path="/" element={<div>概览页</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('LoginPage', () => {
  it('未登录展示登录入口，点击后携带安全 returnTo 发起登录', async () => {
    const user = userEvent.setup();
    const login = vi.fn(async () => undefined);
    setMockSession({ isAuthenticated: false, login });

    renderLogin('/login?returnTo=%2Fsystem%2Fhealth');

    await user.click(screen.getByRole('button', { name: /登\s*录/ }));

    expect(login).toHaveBeenCalledTimes(1);
    expect(login).toHaveBeenCalledWith('/system/health');
  });

  it('恶意 returnTo 回落到 /', async () => {
    const user = userEvent.setup();
    const login = vi.fn(async () => undefined);
    setMockSession({ isAuthenticated: false, login });

    renderLogin('/login?returnTo=//evil.example.com');

    await user.click(screen.getByRole('button', { name: /登\s*录/ }));

    expect(login).toHaveBeenCalledWith('/');
  });

  it('外部 URL returnTo 回落到 /', async () => {
    const user = userEvent.setup();
    const login = vi.fn(async () => undefined);
    setMockSession({ isAuthenticated: false, login });

    renderLogin('/login?returnTo=https%3A%2F%2Fevil.example.com');

    await user.click(screen.getByRole('button', { name: /登\s*录/ }));

    expect(login).toHaveBeenCalledWith('/');
  });

  it('已登录访问 /login 时跳回 returnTo', async () => {
    setMockSession({
      isAuthenticated: true,
      user: { subject: 'dev-admin', name: '管理员', email: 'admin@example.com' },
    });

    renderLogin('/login?returnTo=%2Fsystem%2Fhealth');

    expect(await screen.findByText('系统状态页')).toBeInTheDocument();
  });

  it('已登录且无 returnTo 时跳回 /', async () => {
    setMockSession({
      isAuthenticated: true,
      user: { subject: 'dev-admin', name: '管理员', email: 'admin@example.com' },
    });

    renderLogin('/login');

    expect(await screen.findByText('概览页')).toBeInTheDocument();
  });
});

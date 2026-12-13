import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { meFixture } from '../../test/fixtures/me';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { AppLayout } from './AppLayout';

vi.mock('../auth/AuthProvider', () => import('../../test/mocks/oidc'));

beforeEach(() => {
  resetMockSession();
});

function renderLayout(initialEntry = '/') {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/login" element={<div>登录页</div>} />
        <Route path="/" element={<AppLayout />}>
          <Route index element={<div>概览内容</div>} />
          <Route path="iam/users" element={<div>IAM 用户页</div>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe('AppLayout', () => {
  it('展示 /me 返回的显示名与邮箱', async () => {
    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      user: { subject: 'dev-admin', name: '管理员', email: 'admin@example.com' },
    });

    renderLayout();

    expect(await screen.findByText('管理员')).toBeInTheDocument();
    expect(screen.getByText('admin@example.com')).toBeInTheDocument();
    expect(screen.getByText('概览内容')).toBeInTheDocument();
  });

  it('/me 未就绪时回退到 OIDC profile 展示', () => {
    setMockSession({
      isAuthenticated: true,
      principal: null,
      user: { subject: 'dev-applicant', name: '张申请', email: 'applicant@example.com' },
    });

    renderLayout();

    expect(screen.getByText('张申请')).toBeInTheDocument();
    expect(screen.getByText('applicant@example.com')).toBeInTheDocument();
  });

  it('基础数据菜单按 allowedActions 过滤', async () => {
    setMockSession({
      isAuthenticated: true,
      principal: meFixture,
      allowedActions: ['supplier:read'],
    });

    renderLayout();

    expect(await screen.findByText('供应商')).toBeInTheDocument();
    expect(screen.queryByText('采购类别')).not.toBeInTheDocument();
    expect(screen.queryByText('手工汇率')).not.toBeInTheDocument();
  });

  it('提供 IAM 用户导航', async () => {
    const user = userEvent.setup();
    setMockSession({ isAuthenticated: true, principal: meFixture });

    renderLayout();

    await user.click(screen.getByText('IAM 用户'));

    expect(await screen.findByText('IAM 用户页')).toBeInTheDocument();
  });

  it('退出时调用 logout 并跳转 /login', async () => {
    const user = userEvent.setup();
    const logout = vi.fn(async () => undefined);
    setMockSession({ isAuthenticated: true, principal: meFixture, logout });

    renderLayout();

    await user.click(screen.getByRole('button', { name: /退出登录/ }));

    expect(logout).toHaveBeenCalledTimes(1);
    expect(await screen.findByText('登录页')).toBeInTheDocument();
  });
});

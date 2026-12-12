import { render, screen } from '@testing-library/react';
import { StrictMode } from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { resetMockSession, setMockSession } from '../../test/mocks/oidc';
import { AuthCallbackPage } from './AuthCallbackPage';

vi.mock('../auth/AuthProvider', () => import('../../test/mocks/oidc'));

beforeEach(() => {
  resetMockSession();
});

function renderCallback() {
  return render(
    <MemoryRouter initialEntries={['/auth/callback?code=abc&state=xyz']}>
      <Routes>
        <Route path="/auth/callback" element={<AuthCallbackPage />} />
        <Route path="/system/health" element={<div>系统状态页</div>} />
        <Route path="/" element={<div>概览页</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('AuthCallbackPage', () => {
  it('成功后跳转到安全 returnTo', async () => {
    const completeLogin = vi.fn(async () => ({ returnTo: '/system/health' }));
    setMockSession({ completeLogin });

    renderCallback();

    expect(await screen.findByText('系统状态页')).toBeInTheDocument();
    expect(completeLogin).toHaveBeenCalledTimes(1);
  });

  it('returnTo 为空时默认跳转 /', async () => {
    setMockSession({ completeLogin: vi.fn(async () => ({ returnTo: '/' })) });

    renderCallback();

    expect(await screen.findByText('概览页')).toBeInTheDocument();
  });

  it('失败时展示通用错误，不泄露令牌或完整 OIDC 响应', async () => {
    const completeLogin = vi.fn(async () => {
      throw new Error('access_token=SECRET-TOKEN raw_response={"code":"abc"}');
    });
    setMockSession({ completeLogin });

    renderCallback();

    expect(await screen.findByText('登录失败')).toBeInTheDocument();
    expect(screen.getByText('登录回调处理失败，请重新登录。')).toBeInTheDocument();
    expect(screen.queryByText(/SECRET-TOKEN/)).toBeNull();
    expect(screen.queryByText(/raw_response/)).toBeNull();
  });

  it('StrictMode 下只消费一次回调', async () => {
    const completeLogin = vi.fn(async () => ({ returnTo: '/system/health' }));
    setMockSession({ completeLogin });

    render(
      <StrictMode>
        <MemoryRouter initialEntries={['/auth/callback?code=abc&state=xyz']}>
          <Routes>
            <Route path="/auth/callback" element={<AuthCallbackPage />} />
            <Route path="/system/health" element={<div>系统状态页</div>} />
          </Routes>
        </MemoryRouter>
      </StrictMode>,
    );

    expect(await screen.findByText('系统状态页')).toBeInTheDocument();
    expect(completeLogin).toHaveBeenCalledTimes(1);
  });
});

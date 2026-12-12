import { StrictMode } from 'react';
import type { ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { iamUserListFixture } from '../../test/fixtures/iamUsers';
import { meFixture } from '../../test/fixtures/me';
import { AuthProvider, useSession } from './AuthProvider';

/**
 * 会话缓存清理回归测试。
 *
 * 通过 mock `react-oidc-context` 控制 `isAuthenticated`，真实渲染 AuthProvider
 * 并直接断言 QueryClient 缓存，覆盖退出、401/账号失效等下降沿场景。
 */

const mocks = vi.hoisted(() => {
  const events = {
    addSilentRenewError: vi.fn(),
    removeSilentRenewError: vi.fn(),
  };
  const manager = {
    removeUser: vi.fn(async () => undefined),
    signinRedirectCallback: vi.fn(),
  };
  const auth = {
    isAuthenticated: true,
    isLoading: false,
    user: null as unknown,
    events,
    signinRedirect: vi.fn(async () => undefined),
    removeUser: vi.fn(async () => undefined),
  };
  return { events, manager, auth, getMe: vi.fn() };
});

vi.mock('react-oidc-context', () => ({
  AuthProvider: ({ children }: { children: ReactNode }) => children,
  useAuth: () => mocks.auth,
}));

vi.mock('./authConfig', () => ({
  getAuthManager: () => mocks.manager,
}));

vi.mock('../../shared/api/me', () => ({
  getMe: mocks.getMe,
}));

const ME_KEY = ['me'];
const IAM_USERS_KEY = ['iamUsers', 0, 20, 'ALL', '', 'displayName,asc'];

function setAuthenticated(isAuthenticated: boolean): void {
  mocks.auth.isAuthenticated = isAuthenticated;
  mocks.auth.user = isAuthenticated
    ? { profile: { sub: 'dev-admin', name: '管理员', email: 'admin@example.com' } }
    : null;
}

function Probe() {
  const { isAuthenticated, logout } = useSession();
  return (
    <div>
      <span data-testid="auth-state">{isAuthenticated ? 'yes' : 'no'}</span>
      <button
        onClick={() => {
          void logout();
        }}
      >
        logout
      </button>
    </div>
  );
}

function App({ queryClient }: { queryClient: QueryClient }) {
  return (
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <Probe />
        </AuthProvider>
      </QueryClientProvider>
    </StrictMode>
  );
}

function renderApp() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const utils = render(<App queryClient={queryClient} />);
  return { queryClient, ...utils };
}

beforeEach(() => {
  setAuthenticated(true);
  mocks.getMe.mockReset().mockResolvedValue(meFixture);
  mocks.manager.removeUser.mockClear();
  mocks.auth.removeUser.mockClear();
});

describe('AuthProvider 会话缓存清理', () => {
  it('logout() 立即移除 /me 与 IAM 列表缓存', async () => {
    const user = userEvent.setup();
    // 让 me 查询保持 pending，避免清理后 refetch 干扰断言；
    // 缓存内容手动写入，直接验证 queryClient 状态。
    mocks.getMe.mockReturnValue(new Promise(() => undefined));

    const { queryClient, rerender } = renderApp();
    queryClient.setQueryData(ME_KEY, meFixture);
    queryClient.setQueryData(IAM_USERS_KEY, iamUserListFixture);

    expect(queryClient.getQueryData(ME_KEY)).toEqual(meFixture);
    expect(queryClient.getQueryData(IAM_USERS_KEY)).toEqual(iamUserListFixture);

    await user.click(screen.getByRole('button', { name: 'logout' }));

    await waitFor(() => {
      expect(queryClient.getQueryData(ME_KEY)).toBeUndefined();
      expect(queryClient.getQueryData(IAM_USERS_KEY)).toBeUndefined();
    });
    expect(mocks.manager.removeUser).toHaveBeenCalled();

    // SDK 会话随后变为未认证并触发渲染，缓存仍应为空。
    setAuthenticated(false);
    rerender(<App queryClient={queryClient} />);
    await waitFor(() => {
      expect(screen.getByTestId('auth-state')).toHaveTextContent('no');
      expect(queryClient.getQueryData(ME_KEY)).toBeUndefined();
      expect(queryClient.getQueryData(IAM_USERS_KEY)).toBeUndefined();
    });
  });

  it('会话由已认证变为未认证时清空全部查询缓存', async () => {
    const { queryClient, rerender } = renderApp();

    await waitFor(() => {
      expect(queryClient.getQueryData(ME_KEY)).toEqual(meFixture);
    });
    queryClient.setQueryData(IAM_USERS_KEY, iamUserListFixture);
    expect(queryClient.getQueryData(IAM_USERS_KEY)).toEqual(iamUserListFixture);

    // 模拟 401 / USER_DISABLED / USER_NOT_PROVISIONED 后 SDK 状态失效。
    setAuthenticated(false);
    rerender(<App queryClient={queryClient} />);

    await waitFor(() => {
      expect(screen.getByTestId('auth-state')).toHaveTextContent('no');
      expect(queryClient.getQueryData(ME_KEY)).toBeUndefined();
      expect(queryClient.getQueryData(IAM_USERS_KEY)).toBeUndefined();
    });
    // 非 logout 路径不应调用显式退出。
    expect(mocks.auth.removeUser).not.toHaveBeenCalled();
  });

  it('首次挂载即未登录时不清空已有缓存，也不请求 /me', async () => {
    setAuthenticated(false);
    const { queryClient } = renderApp();
    queryClient.setQueryData(IAM_USERS_KEY, iamUserListFixture);

    await waitFor(() => {
      expect(screen.getByTestId('auth-state')).toHaveTextContent('no');
    });

    expect(queryClient.getQueryData(IAM_USERS_KEY)).toEqual(iamUserListFixture);
    expect(mocks.getMe).not.toHaveBeenCalled();
  });

  it('正常登录（未认证到已认证）不清空缓存', async () => {
    setAuthenticated(false);
    const { queryClient, rerender } = renderApp();
    queryClient.setQueryData(IAM_USERS_KEY, iamUserListFixture);

    setAuthenticated(true);
    rerender(<App queryClient={queryClient} />);

    await waitFor(() => {
      expect(mocks.getMe).toHaveBeenCalled();
    });
    expect(queryClient.getQueryData(IAM_USERS_KEY)).toEqual(iamUserListFixture);
  });
});

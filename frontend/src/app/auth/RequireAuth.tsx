import { Spin, Typography } from 'antd';
import { Navigate, useLocation } from 'react-router-dom';
import type { ReactNode } from 'react';
import { useSession } from './AuthProvider';

/**
 * 受保护路由守卫。
 *
 * - OIDC 初始化或已认证但 `/me` 尚未返回时展示 loading；
 * - 未登录重定向到 `/login`，通过 `returnTo` 保留完整站内路径（含 query/hash）；
 * - 已登录渲染业务内容。
 *
 * 401 由统一 client 清理会话，会话失效后本守卫自然重定向，不额外触发登录跳转，避免循环。
 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading, isPrincipalLoading } = useSession();
  const location = useLocation();

  if (isLoading || (isAuthenticated && isPrincipalLoading)) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 16,
        }}
      >
        <Spin size="large" />
        <Typography.Text type="secondary">正在加载…</Typography.Text>
      </div>
    );
  }

  if (!isAuthenticated) {
    const returnTo = `${location.pathname}${location.search}${location.hash}`;
    return <Navigate to={`/login?returnTo=${encodeURIComponent(returnTo)}`} replace />;
  }

  return <>{children}</>;
}

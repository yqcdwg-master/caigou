import { createBrowserRouter } from 'react-router-dom';
import { RequireAuth } from './auth/RequireAuth';
import { AppLayout } from './layout/AppLayout';
import { AuthCallbackPage } from './pages/AuthCallbackPage';
import { HealthPage } from './pages/HealthPage';
import { HomePage } from './pages/HomePage';
import { IamUsersPage } from './pages/IamUsersPage';
import { LoginPage } from './pages/LoginPage';
import { NotFoundPage } from './pages/NotFoundPage';

export const router = createBrowserRouter([
  // 认证页面保持公开，不进入业务 Layout（无导航/侧边栏）。
  { path: '/login', element: <LoginPage /> },
  { path: '/auth/callback', element: <AuthCallbackPage /> },
  {
    path: '/',
    // 业务路由统一受 RequireAuth 保护；认证页保持公开。
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <HomePage /> },
      { path: 'system/health', element: <HealthPage /> },
      { path: 'iam/users', element: <IamUsersPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);

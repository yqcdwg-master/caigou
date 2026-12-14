import { createBrowserRouter } from 'react-router-dom';
import { RequireAction } from './auth/RequireAction';
import { RequireAuth } from './auth/RequireAuth';
import { AppLayout } from './layout/AppLayout';
import { AuthCallbackPage } from './pages/AuthCallbackPage';
import { AuditEventsPage } from './pages/AuditEventsPage';
import { BaseDataPage } from './pages/BaseDataPage';
import { FxRatesPage } from './pages/FxRatesPage';
import { HealthPage } from './pages/HealthPage';
import { HomePage } from './pages/HomePage';
import { IamUsersPage } from './pages/IamUsersPage';
import { LoginPage } from './pages/LoginPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { SupplierImportPage } from './pages/SupplierImportPage';
import { SupplierListPage } from './pages/SupplierListPage';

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
      {
        path: 'base/suppliers',
        element: (
          <RequireAction action="supplier:read">
            <SupplierListPage />
          </RequireAction>
        ),
      },
      {
        path: 'base/suppliers/import',
        element: (
          <RequireAction action="supplier:import">
            <SupplierImportPage />
          </RequireAction>
        ),
      },
      {
        path: 'base/data/categories',
        element: (
          <RequireAction action="base_data:read">
            <BaseDataPage type="categories" />
          </RequireAction>
        ),
      },
      {
        path: 'base/data/uoms',
        element: (
          <RequireAction action="base_data:read">
            <BaseDataPage type="uoms" />
          </RequireAction>
        ),
      },
      {
        path: 'base/data/currencies',
        element: (
          <RequireAction action="base_data:read">
            <BaseDataPage type="currencies" />
          </RequireAction>
        ),
      },
      {
        path: 'base/data/delivery-locations',
        element: (
          <RequireAction action="base_data:read">
            <BaseDataPage type="delivery-locations" />
          </RequireAction>
        ),
      },
      {
        path: 'base/fx-rates',
        element: (
          <RequireAction action="fx_rate:read">
            <FxRatesPage />
          </RequireAction>
        ),
      },
      {
        path: 'audit/events',
        element: (
          <RequireAction action="audit:read">
            <AuditEventsPage />
          </RequireAction>
        ),
      },
      { path: 'iam/users', element: <IamUsersPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);

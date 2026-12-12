import { RouterProvider } from 'react-router-dom';
import { AuthProvider } from './auth/AuthProvider';
import { Providers } from './providers';
import { router } from './router';

export function App() {
  // Providers 提供 QueryClient；AuthProvider 内部使用 TanStack Query 读取 `/me`，
  // 因此必须位于 QueryClientProvider 之内。
  return (
    <Providers>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </Providers>
  );
}

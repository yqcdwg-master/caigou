import { RouterProvider } from 'react-router-dom';
import { AuthProvider } from './auth/AuthProvider';
import { Providers } from './providers';
import { router } from './router';

export function App() {
  return (
    <AuthProvider>
      <Providers>
        <RouterProvider router={router} />
      </Providers>
    </AuthProvider>
  );
}

import { useAuth } from '@/src/contexts/auth';
import { OrganizationProvider } from '@/src/contexts/organization';
import type { ReactNode } from 'react';
import { LoginPage } from './login-page';

export function Protected({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return <div>Loading...</div>;
  }

  if (!user) {
    return <LoginPage />;
  }

  return <OrganizationProvider>{children}</OrganizationProvider>;
}

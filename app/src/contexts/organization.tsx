import { useAuth } from '@/src/contexts/auth';
import { useNavigate } from '@tanstack/react-router';
import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';

type Organization = {
  id: string;
  name: string;
  role: string;
};

type OrganizationContextType = {
  currentOrganization: Organization | null;
  setCurrentOrganization: (org: Organization) => void;
};

const OrganizationContext = createContext<OrganizationContextType | null>(null);

export function OrganizationProvider({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  const navigate = useNavigate();
  const [currentOrganization, setCurrentOrganization] =
    useState<Organization | null>(null);

  useEffect(() => {
    if (isLoading || !user) return;

    if (user.organizations.length < 1) {
      setCurrentOrganization(null);
      void navigate({ to: '/create-organization', replace: true });
    } else if (
      !currentOrganization ||
      !user.organizations.some((org) => org.id === currentOrganization.id)
    ) {
      console.log('GETS HERE!!');
      console.log(`User Orgs: ${user.organizations[0].name}`);
      setCurrentOrganization(user.organizations[0]);
      void navigate({ to: '/', replace: true });
    }
  }, [user, isLoading, navigate, currentOrganization]);

  const value = {
    currentOrganization,
    setCurrentOrganization,
  };

  return (
    <OrganizationContext.Provider value={value}>
      {children}
    </OrganizationContext.Provider>
  );
}

export function useOrganization() {
  const context = useContext(OrganizationContext);
  if (!context) {
    throw new Error(
      'useOrganization must be used within an OrganizationProvider'
    );
  }
  return context;
}

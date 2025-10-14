import { CreateOrganizationPage } from '@/src/components/create-organization-page';
import { Protected } from '@/src/components/protected';
import { createFileRoute } from '@tanstack/react-router';

export const Route = createFileRoute('/create-organization')({
  component: CreateOrganization,
});

function CreateOrganization() {
  return (
    <Protected>
      <CreateOrganizationPage />
    </Protected>
  );
}

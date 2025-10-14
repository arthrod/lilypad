import { type ErrorResponse } from '@/worker/api/organizations/schemas';
import { useMutation, useQueryClient } from '@tanstack/react-query';

interface DeleteOrganizationResponse {
  success: boolean;
  error?: string;
}

async function deleteOrganization(
  organizationId: string
): Promise<DeleteOrganizationResponse> {
  const response = await fetch(`/api/organizations/${organizationId}`, {
    method: 'DELETE',
    credentials: 'include',
  });

  if (!response.ok) {
    const errorData = await response.json<ErrorResponse>();
    throw new Error(errorData.error);
  }

  return response.json();
}

export function useDeleteOrganization() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (organizationId: string) => deleteOrganization(organizationId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['auth', 'me'] });
    },
  });
}

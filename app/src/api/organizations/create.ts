import { type ErrorResponse } from '@/worker/api/organizations/schemas';
import { useMutation, useQueryClient } from '@tanstack/react-query';

interface CreateOrganizationRequest {
  name: string;
}

interface CreateOrganizationResponse {
  success: boolean;
  organization?: {
    id: string;
    name: string;
    role: string;
  };
  error?: string;
}

async function createOrganization(
  name: string
): Promise<CreateOrganizationResponse> {
  const response = await fetch('/api/organizations', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'include',
    body: JSON.stringify({ name } satisfies CreateOrganizationRequest),
  });

  if (!response.ok) {
    const errorData = await response.json<ErrorResponse>();
    throw new Error(errorData.error);
  }

  return response.json();
}

export function useCreateOrganization() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (name: string) => createOrganization(name),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['auth', 'me'] });
    },
  });
}

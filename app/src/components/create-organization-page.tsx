import { useCreateOrganization } from '@/src/api/organizations';
import { OrganizationNameSchema } from '@/worker/api/organizations/schemas';
import { useForm } from '@tanstack/react-form';
import { useNavigate } from '@tanstack/react-router';
import { useState } from 'react';
import { Button } from './ui/button';
import { Card } from './ui/card';

export function CreateOrganizationPage() {
  const navigate = useNavigate();
  const createOrganization = useCreateOrganization();
  const [defaultName] = useState(
    `Workspace-${Array.from(
      crypto.getRandomValues(new Uint8Array(5)),
      (b) => 'abcdefghijklmnopqrstuvwxyz0123456789'[b % 36]
    ).join('')}`
  );
  const [submitError, setSubmitError] = useState<string | null>(null);

  const form = useForm({
    defaultValues: {
      name: defaultName,
    },
    onSubmit: async ({ value }) => {
      setSubmitError(null);
      try {
        await createOrganization.mutateAsync(value.name);
        void navigate({ to: '/' });
      } catch (error) {
        setSubmitError(
          error instanceof Error
            ? error.message
            : 'Failed to create organization'
        );
      }
    },
  });

  return (
    <div className="w-screen h-screen flex flex-col justify-center items-center p-4 bg-background">
      <Card className="w-full max-w-md p-6">
        <div className="space-y-6">
          <div className="space-y-2 text-center">
            <h1 className="text-2xl font-semibold tracking-tight">
              Create your organization
            </h1>
            <p className="text-sm text-muted-foreground">
              Get started by creating your first organization
            </p>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              e.stopPropagation();
              void form.handleSubmit();
            }}
            className="space-y-4"
          >
            <form.Field
              name="name"
              validators={{
                onChange: OrganizationNameSchema,
              }}
            >
              {(field) => (
                <div className="space-y-2">
                  <label
                    htmlFor={field.name}
                    className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                  >
                    Organization name
                  </label>
                  <input
                    id={field.name}
                    type="text"
                    value={field.state.value}
                    onChange={(e) => field.handleChange(e.target.value)}
                    onBlur={field.handleBlur}
                    className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-base shadow-xs transition-colors placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50 md:text-sm"
                    placeholder="Enter organization name"
                    disabled={createOrganization.isPending}
                    autoFocus
                  />
                  {field.state.meta.isTouched &&
                    field.state.meta.errors.length > 0 && (
                      <p className="text-sm text-destructive">
                        {field.state.meta.errors[0]?.message || 'Invalid input'}
                      </p>
                    )}
                </div>
              )}
            </form.Field>

            {submitError && (
              <div className="text-sm text-destructive bg-destructive/10 p-3 rounded-md">
                {submitError}
              </div>
            )}

            <form.Subscribe
              selector={(state) => [state.canSubmit, state.isSubmitting]}
            >
              {([canSubmit, isSubmitting]) => (
                <Button
                  type="submit"
                  className="w-full"
                  disabled={!canSubmit || isSubmitting}
                >
                  {isSubmitting ? 'Creating...' : 'Create organization'}
                </Button>
              )}
            </form.Subscribe>
          </form>
        </div>
      </Card>
    </div>
  );
}

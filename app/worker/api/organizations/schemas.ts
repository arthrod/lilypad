import { z } from '@hono/zod-openapi';

// Organization name validation rules
const ORG_NAME_MIN_LENGTH = 3;
const ORG_NAME_MAX_LENGTH = 100;
const ORG_NAME_PATTERN = /^[a-zA-Z0-9\s_-]+$/;

export const OrganizationNameSchema = z
  .string()
  .min(
    ORG_NAME_MIN_LENGTH,
    `Organization name must be at least ${ORG_NAME_MIN_LENGTH} characters`
  )
  .max(
    ORG_NAME_MAX_LENGTH,
    `Organization name must not exceed ${ORG_NAME_MAX_LENGTH} characters`
  )
  .regex(
    ORG_NAME_PATTERN,
    'Organization name can only contain letters, numbers, spaces, hyphens, and underscores'
  )
  .openapi({
    example: 'Workspace-abc12',
  });

export const CreateOrganizationRequestSchema = z
  .object({
    name: OrganizationNameSchema,
  })
  .openapi('CreateOrganizationRequest');

export const OrganizationSchema = z
  .object({
    id: z.string().uuid(),
    name: z.string(),
    role: z.enum(['OWNER', 'ADMIN', 'DEVELOPER', 'ANNOTATOR']),
  })
  .openapi('Organization');

export const CreateOrganizationResponseSchema = z
  .object({
    success: z.boolean(),
    organization: OrganizationSchema,
  })
  .openapi('CreateOrganizationResponse');

export const ListOrganizationsResponseSchema = z
  .object({
    success: z.boolean(),
    organizations: z.array(OrganizationSchema),
  })
  .openapi('ListOrganizationsResponse');

export const ErrorResponseSchema = z
  .object({
    success: z.boolean(),
    error: z.string(),
  })
  .openapi('ErrorResponse');

export const DeleteOrganizationRequestSchema = z
  .object({
    organizationId: z.string().uuid(),
  })
  .openapi('DeleteOrganizationRequest');

export const DeleteOrganizationResponseSchema = z
  .object({
    success: z.boolean(),
  })
  .openapi('DeleteOrganizationResponse');

export type CreateOrganizationRequest = z.infer<
  typeof CreateOrganizationRequestSchema
>;
export type Organization = z.infer<typeof OrganizationSchema>;
export type CreateOrganizationResponse = z.infer<
  typeof CreateOrganizationResponseSchema
>;
export type ListOrganizationsResponse = z.infer<
  typeof ListOrganizationsResponseSchema
>;
export type ErrorResponse = z.infer<typeof ErrorResponseSchema>;
export type DeleteOrganizationRequest = z.infer<
  typeof DeleteOrganizationRequestSchema
>;
export type DeleteOrganizationResponse = z.infer<
  typeof DeleteOrganizationResponseSchema
>;

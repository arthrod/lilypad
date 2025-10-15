import { createRoute } from '@hono/zod-openapi';
import { ErrorResponseSchema } from '../shared/schemas';
import {
  CreateOrganizationRequestSchema,
  CreateOrganizationResponseSchema,
  DeleteOrganizationRequestSchema,
  DeleteOrganizationResponseSchema,
  ListOrganizationsResponseSchema,
} from './schemas';

export const createOrganizationRoute = createRoute({
  method: 'post',
  path: '/organizations',
  tags: ['Organizations'],
  summary: 'Create a new organization',
  description:
    'Creates a new organization and assigns the authenticated user as the owner.',
  request: {
    body: {
      content: {
        'application/json': {
          schema: CreateOrganizationRequestSchema,
        },
      },
    },
  },
  responses: {
    200: {
      content: {
        'application/json': {
          schema: CreateOrganizationResponseSchema,
        },
      },
      description: 'Organization created successfully',
    },
    400: {
      content: {
        'application/json': {
          schema: ErrorResponseSchema,
        },
      },
      description: 'Invalid request or organization name already exists',
    },
    401: {
      content: {
        'application/json': {
          schema: ErrorResponseSchema,
        },
      },
      description: 'Unauthorized',
    },
    500: {
      content: {
        'application/json': {
          schema: ErrorResponseSchema,
        },
      },
      description: 'Internal server error',
    },
  },
});

export const listOrganizationsRoute = createRoute({
  method: 'get',
  path: '/organizations',
  tags: ['Organizations'],
  summary: 'List user organizations',
  description:
    'Returns all organizations that the authenticated user is a member of.',
  responses: {
    200: {
      content: {
        'application/json': {
          schema: ListOrganizationsResponseSchema,
        },
      },
      description: 'Organizations retrieved successfully',
    },
    401: {
      content: {
        'application/json': {
          schema: ErrorResponseSchema,
        },
      },
      description: 'Unauthorized',
    },
    500: {
      content: {
        'application/json': {
          schema: ErrorResponseSchema,
        },
      },
      description: 'Internal server error',
    },
  },
});

export const deleteOrganizationRoute = createRoute({
  method: 'delete',
  path: '/organizations/:organizationId',
  tags: ['Organizations'],
  summary: 'Delete an organization',
  description:
    'Deletes an organization and all associated memberships. This action cannot be undone.',
  request: {
    params: DeleteOrganizationRequestSchema,
  },
  responses: {
    200: {
      content: {
        'application/json': {
          schema: DeleteOrganizationResponseSchema,
        },
      },
      description: 'Organization deleted successfully',
    },
    401: {
      content: {
        'application/json': {
          schema: ErrorResponseSchema,
        },
      },
      description: 'Unauthorized',
    },
    404: {
      content: {
        'application/json': {
          schema: ErrorResponseSchema,
        },
      },
      description: 'Organization not found',
    },
    500: {
      content: {
        'application/json': {
          schema: ErrorResponseSchema,
        },
      },
      description: 'Internal server error',
    },
  },
});

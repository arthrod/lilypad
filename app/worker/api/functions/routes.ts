import { createRoute, z } from '@hono/zod-openapi';
import {
  CreateFunctionRequestSchema,
  CreateFunctionResponseSchema,
  GetFunctionResponseSchema,
} from './schemas';

export const createFunctionRoute = createRoute({
  method: 'post',
  path: '/v1/functions',
  tags: ['Functions'],
  summary: 'Create a new function version',
  description:
    'Creates a new function version with the provided code, hash, and metadata',
  request: {
    body: {
      content: {
        'application/json': {
          schema: CreateFunctionRequestSchema,
        },
      },
    },
  },
  responses: {
    201: {
      content: {
        'application/json': {
          schema: CreateFunctionResponseSchema,
        },
      },
      description: 'Function created successfully',
    },
    400: {
      description: 'Invalid request format',
    },
    500: {
      description: 'Internal server error',
    },
  },
});

export const getFunctionByHashRoute = createRoute({
  method: 'get',
  path: '/v1/functions/{function_hash}',
  tags: ['Functions'],
  summary: 'Get function by hash',
  description: 'Retrieves a function by its hash',
  request: {
    params: z.object({
      function_hash: z.string(),
    }),
  },
  responses: {
    200: {
      content: {
        'application/json': {
          schema: GetFunctionResponseSchema,
        },
      },
      description: 'Function retrieved successfully',
    },
    404: {
      description: 'Function not found',
    },
    500: {
      description: 'Internal server error',
    },
  },
});

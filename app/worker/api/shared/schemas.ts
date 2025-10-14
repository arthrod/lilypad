import { z } from '@hono/zod-openapi';

// Common error response schema used across all API endpoints
export const ErrorResponseSchema = z
  .object({
    success: z.boolean(),
    error: z.string(),
  })
  .openapi('ErrorResponse');

export type ErrorResponse = z.infer<typeof ErrorResponseSchema>;

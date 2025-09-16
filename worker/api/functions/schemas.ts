import { z } from '@hono/zod-openapi';

const DependencyInfoSchema = z
  .object({
    version: z.string(),
    extras: z.array(z.string()).nullable(),
  })
  .openapi('DependencyInfo');

export const FunctionSchema = z
  .object({
    uuid: z.uuid(),
    code: z.string(),
    hash: z.string(),
    name: z.string(),
    signature: z.string(),
    dependencies: z.record(z.string(), DependencyInfoSchema),
  })
  .openapi('Function');

export const CreateFunctionRequestSchema = z
  .object({
    code: z.string(),
    hash: z.string(),
    name: z.string(),
    signature: z.string(),
    dependencies: z.record(z.string(), DependencyInfoSchema).default({}),
  })
  .openapi('CreateFunctionRequest');

export const CreateFunctionResponseSchema = FunctionSchema;

export const GetFunctionResponseSchema = FunctionSchema;

export type DependencyInfo = z.infer<typeof DependencyInfoSchema>;
export type Function = z.infer<typeof FunctionSchema>;
export type CreateFunctionRequest = z.infer<typeof CreateFunctionRequestSchema>;
export type CreateFunctionResponse = z.infer<
  typeof CreateFunctionResponseSchema
>;
export type GetFunctionResponse = z.infer<typeof GetFunctionResponseSchema>;

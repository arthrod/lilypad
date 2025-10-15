import type { Database } from '@/db/types';
import type { Environment } from '@/worker/environment';
import type { Context } from 'hono';
import type {
  CreateFunctionRequest,
  CreateFunctionResponse,
  GetFunctionResponse,
} from './schemas';

const mockFunctions = new Map<string, CreateFunctionResponse>();

export async function handleCreateFunction(
  c: Context<{ Bindings: Environment; Variables: { db: Database } }>
) {
  const request = await c.req.json<CreateFunctionRequest>();

  const functionData: CreateFunctionResponse = {
    uuid: crypto.randomUUID(),
    code: request.code,
    hash: request.hash,
    name: request.name,
    signature: request.signature,
    dependencies: request.dependencies || {},
  };

  const key = request.hash;
  mockFunctions.set(key, functionData);

  console.log(
    `[FUNCTIONS DEBUG] Created function: ${functionData.name} with hash: ${functionData.hash}`
  );
  console.log(
    '[FUNCTIONS DEBUG] Function data:',
    JSON.stringify(functionData, null, 2)
  );

  return c.json(functionData, 201);
}

export function handleGetFunctionByHash(
  c: Context<{ Bindings: Environment; Variables: { db: Database } }>
) {
  const { function_hash } = c.req.param();

  const key = function_hash;
  const functionData = mockFunctions.get(key);

  if (!functionData) {
    console.log(`[FUNCTIONS DEBUG] Function not found: hash=${function_hash}`);
    return c.json({ error: 'Function not found' }, 404);
  }

  console.log(
    `[FUNCTIONS DEBUG] Retrieved function: ${functionData.name} with hash: ${functionData.hash}`
  );

  const response: GetFunctionResponse = functionData;
  return c.json(response);
}

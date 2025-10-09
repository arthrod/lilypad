import { OpenAPIHono } from '@hono/zod-openapi';

import type { Environment } from '@/worker/environment';
import {
  handleCreateFunction,
  handleGetFunctionByHash,
} from './functions/handlers';
import {
  createFunctionRoute,
  getFunctionByHashRoute,
} from './functions/routes';
import { handleTraces } from './traces/handlers';
import { tracesRoute } from './traces/routes';

export const apiRouter = new OpenAPIHono<{
  Bindings: Environment;
}>();

apiRouter.openapi(tracesRoute, handleTraces);
apiRouter.openapi(createFunctionRoute, handleCreateFunction);
apiRouter.openapi(getFunctionByHashRoute, handleGetFunctionByHash);

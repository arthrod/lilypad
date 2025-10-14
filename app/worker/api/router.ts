import { OpenAPIHono } from '@hono/zod-openapi';

import type { User } from '@/db/schema';
import type { Database } from '@/db/types';
import { authSessionMiddleware } from '@/worker/auth';
import type { Environment } from '@/worker/environment';
import {
  handleCreateFunction,
  handleGetFunctionByHash,
} from './functions/handlers';
import {
  createFunctionRoute,
  getFunctionByHashRoute,
} from './functions/routes';
import {
  handleCreateOrganization,
  handleDeleteOrganization,
  handleListOrganizations,
} from './organizations/handlers';
import {
  createOrganizationRoute,
  deleteOrganizationRoute,
  listOrganizationsRoute,
} from './organizations/routes';
import { handleTraces } from './traces/handlers';
import { tracesRoute } from './traces/routes';

export const apiRouter = new OpenAPIHono<{
  Bindings: Environment;
  Variables: {
    db: Database;
    user?: User;
  };
}>();

apiRouter.openapi(tracesRoute, handleTraces);

apiRouter.openapi(createFunctionRoute, handleCreateFunction);
apiRouter.openapi(getFunctionByHashRoute, handleGetFunctionByHash);

// TODO: update to enable API key access once implemented
apiRouter.use('/organizations/*', authSessionMiddleware);
// @ts-ignore TODO: handle type error here due to requiring `user: User`
//                  but `apiRouter` has `user?: User` as optional.
apiRouter.openapi(createOrganizationRoute, handleCreateOrganization);
// @ts-ignore TODO: same type error
apiRouter.openapi(listOrganizationsRoute, handleListOrganizations);
// @ts-ignore TODO: same type error
apiRouter.openapi(deleteOrganizationRoute, handleDeleteOrganization);

import { db } from '@/tests/db';
import app from '@/worker/app';
import type { Environment } from '@/worker/environment';
import { OpenAPIHono } from '@hono/zod-openapi';
import type { Context, Next } from 'hono';
import { vi } from 'vitest';

export const TEST_ENV = {
  ENVIRONMENT: 'test',
  DATABASE_URL:
    process.env.TEST_DATABASE_URL ||
    process.env.DATABASE_URL ||
    'postgresql://test@localhost/test',
};

vi.mock('@/db/middleware', () => ({
  dbMiddleware: async (c: any, next: any) => {
    c.set('db', db);
    await next();
  },
}));

export const testEnvMiddleware = async (c: Context, next: Next) => {
  if (!c.env) {
    c.env = {};
  }
  for (const key in TEST_ENV) {
    if (!(key in c.env)) {
      c.env[key] = TEST_ENV[key as keyof typeof TEST_ENV];
    }
  }
  await next();
};

export function createTestApp(
  app: OpenAPIHono<{ Bindings: Environment }>
): OpenAPIHono<{ Bindings: Environment }> {
  const testApp = new OpenAPIHono<{ Bindings: Environment }>();
  testApp.use('*', testEnvMiddleware);
  testApp.route('/', app);
  // testApp.notFound(notFoundHandler);

  return testApp;
}

export const testApp = createTestApp(app);

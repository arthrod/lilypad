import type { NeonQueryFunction } from '@neondatabase/serverless';
import type { NeonHttpDatabase } from 'drizzle-orm/neon-http';
import type { NodePgDatabase } from 'drizzle-orm/node-postgres';
import type { Pool } from 'pg';
import { vi } from 'vitest';

export type DbMocks = {
  neon: typeof import('@neondatabase/serverless').neon;
  mockNeonClient: NeonQueryFunction<boolean, boolean>;
  mockNeonDb: NeonHttpDatabase & {
    $client: NeonQueryFunction<any, any>;
  };
  drizzleNeon: typeof import('drizzle-orm/neon-http').drizzle;
  Pool: typeof Pool;
  mockNodePgPool: Pool;
  mockNodePgDb: NodePgDatabase & {
    $client: Pool;
  };
  drizzleNodePg: typeof import('drizzle-orm/node-postgres').drizzle;
};

export const withMockDb = (testFn: (mocks: DbMocks) => Promise<void>) => {
  return async () => {
    vi.mock('@neondatabase/serverless');
    vi.mock('drizzle-orm/neon-http');
    vi.mock('drizzle-orm/node-postgres');
    vi.mock('pg');

    const { neon } = await import('@neondatabase/serverless');
    const { drizzle: drizzleNeon } = await import('drizzle-orm/neon-http');
    const pgModule = await import('pg');
    const Pool = pgModule.default?.Pool || pgModule.Pool;
    const { drizzle: drizzleNodePg } = await import(
      'drizzle-orm/node-postgres'
    );

    const mockNeonClient = {} as NeonQueryFunction<boolean, boolean>;
    vi.mocked(neon).mockClear();
    vi.mocked(neon).mockReturnValue(mockNeonClient);

    const mockNeonDb = {} as NeonHttpDatabase & {
      $client: NeonQueryFunction<any, any>;
    };
    vi.mocked(drizzleNeon).mockClear();
    vi.mocked(drizzleNeon).mockReturnValue(mockNeonDb);

    const mockNodePgPool = {} as Pool;
    vi.mocked(Pool).mockClear();
    vi.mocked(Pool).mockReturnValue(mockNodePgPool);

    const mockNodePgDb = {} as NodePgDatabase & {
      $client: Pool;
    };
    vi.mocked(drizzleNodePg).mockClear();
    vi.mocked(drizzleNodePg).mockReturnValue(mockNodePgDb);

    const mocks: DbMocks = {
      neon,
      mockNeonClient,
      mockNeonDb,
      drizzleNeon,
      Pool,
      mockNodePgPool,
      mockNodePgDb,
      drizzleNodePg,
    };

    try {
      await testFn(mocks);
    } finally {
      vi.mocked(neon).mockClear();
      vi.mocked(drizzleNeon).mockClear();
      vi.mocked(Pool).mockClear();
      vi.mocked(drizzleNodePg).mockClear();
    }
  };
};

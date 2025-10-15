import { withMockDb } from '@/tests/db/middleware';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  createDbConnection,
  createNeonDbConnection,
  createPostgresDbConnection,
} from './utils';

describe('Database Utilities', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('createNeonDbConnection', () => {
    it(
      'should create Neon database connection',
      withMockDb(async (mocks) => {
        const databaseUrl = 'postgresql://user:pass@neon.tech/db';
        const connection = createNeonDbConnection(databaseUrl);

        expect(mocks.neon).toHaveBeenCalledWith(databaseUrl);
        expect(mocks.drizzleNeon).toHaveBeenCalledWith(mocks.mockNeonClient);
        expect(connection).toBe(mocks.mockNeonDb);
      })
    );

    it(
      'should handle different Neon URL formats',
      withMockDb(async (mocks) => {
        const urls = [
          'postgresql://user:pass@ep-cool-darkness-123456.us-east-2.aws.neon.tech/neondb',
          'postgres://user:pass@neon-proxy-123.neon.dev/mydb',
        ];

        urls.forEach((url) => {
          createNeonDbConnection(url);
        });

        expect(mocks.neon).toHaveBeenCalledTimes(2);
        expect(mocks.neon).toHaveBeenNthCalledWith(1, urls[0]);
        expect(mocks.neon).toHaveBeenNthCalledWith(2, urls[1]);
      })
    );
  });

  describe('createPostgresDbConnection', () => {
    it(
      'should create node-postgres database connection',
      withMockDb(async (mocks) => {
        const databaseUrl = 'postgresql://user:pass@localhost:5432/db';
        const connection = createPostgresDbConnection(databaseUrl);

        expect(mocks.Pool).toHaveBeenCalledWith({
          connectionString: databaseUrl,
        });
        expect(mocks.drizzleNodePg).toHaveBeenCalledWith(mocks.mockNodePgPool);
        expect(connection).toBe(mocks.mockNodePgDb);
      })
    );

    it(
      'should handle different PostgreSQL URL formats',
      withMockDb(async (mocks) => {
        const urls = [
          'postgresql://user:pass@localhost:5432/db',
          'postgres://user:pass@127.0.0.1:5432/db',
          'postgresql://user:pass@remote-host.com:5432/db',
        ];

        urls.forEach((url) => {
          createPostgresDbConnection(url);
        });

        expect(mocks.Pool).toHaveBeenCalledTimes(3);
        expect(mocks.Pool).toHaveBeenNthCalledWith(1, {
          connectionString: urls[0],
        });
        expect(mocks.Pool).toHaveBeenNthCalledWith(2, {
          connectionString: urls[1],
        });
        expect(mocks.Pool).toHaveBeenNthCalledWith(3, {
          connectionString: urls[2],
        });
      })
    );
  });

  describe('createDbConnection', () => {
    it(
      'should create Neon connection for neon.tech URLs',
      withMockDb(async (mocks) => {
        const neonUrl = 'postgresql://user:pass@ep-123.neon.tech/db';
        const connection = createDbConnection(neonUrl);

        expect(mocks.neon).toHaveBeenCalledWith(neonUrl);
        expect(mocks.drizzleNeon).toHaveBeenCalledWith(mocks.mockNeonClient);
        expect(connection).toBe(mocks.mockNeonDb);
      })
    );

    it(
      'should create Neon connection for neon.dev URLs',
      withMockDb(async (mocks) => {
        const neonUrl = 'postgresql://user:pass@ep-456.neon.dev/db';
        const connection = createDbConnection(neonUrl);

        expect(mocks.neon).toHaveBeenCalledWith(neonUrl);
        expect(mocks.drizzleNeon).toHaveBeenCalledWith(mocks.mockNeonClient);
        expect(connection).toBe(mocks.mockNeonDb);
      })
    );

    it(
      'should create node-postgres connection for non-Neon URLs',
      withMockDb(async (mocks) => {
        const regularUrl = 'postgresql://user:pass@localhost:5432/db';
        const connection = createDbConnection(regularUrl);

        expect(mocks.Pool).toHaveBeenCalledWith({
          connectionString: regularUrl,
        });
        expect(mocks.drizzleNodePg).toHaveBeenCalledWith(mocks.mockNodePgPool);
        expect(connection).toBe(mocks.mockNodePgDb);
      })
    );

    it(
      'should handle various non-Neon URL formats',
      withMockDb(async (mocks) => {
        const nonNeonUrls = [
          'postgresql://user:pass@localhost:5432/db',
          'postgres://user:pass@127.0.0.1:5432/db',
          'postgresql://user:pass@aws-rds.amazonaws.com:5432/db',
          'postgresql://user:pass@supabase.co:5432/db',
          'postgresql://user:pass@railway.app:5432/db',
        ];

        nonNeonUrls.forEach((url) => {
          const connection = createDbConnection(url);
          expect(connection).toStrictEqual(mocks.mockNodePgDb);
        });

        expect(mocks.Pool).toHaveBeenCalledTimes(5);
      })
    );

    it(
      'should be case sensitive for Neon detection',
      withMockDb(async (mocks) => {
        const upperCaseNeon = 'postgresql://user:pass@ep-123.NEON.TECH/db';
        const mixedCaseNeon = 'postgresql://user:pass@ep-123.NeOn.TeCh/db';

        const connection1 = createDbConnection(upperCaseNeon);
        const connection2 = createDbConnection(mixedCaseNeon);

        expect(connection1).toStrictEqual(mocks.mockNodePgDb);
        expect(connection2).toStrictEqual(mocks.mockNodePgDb);
        expect(mocks.Pool).toHaveBeenCalledTimes(2);
        expect(mocks.neon).not.toHaveBeenCalled();
      })
    );

    it.skip(
      'should handle edge cases in URL detection',
      withMockDb(async (mocks) => {
        const edgeCases = [
          'postgresql://user:pass@neon-tech.com/db',
          'postgresql://user:pass@neon.technology/db',
          'postgresql://user:pass@ep-123-neon.tech.com/db',
        ];

        edgeCases.forEach((url) => {
          const connection = createDbConnection(url);
          expect(connection).toStrictEqual(mocks.mockNodePgDb);
        });

        expect(mocks.Pool).toHaveBeenCalledTimes(3);
        expect(mocks.neon).not.toHaveBeenCalled();
      })
    );
  });
});

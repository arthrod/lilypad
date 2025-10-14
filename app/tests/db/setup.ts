import * as dotenv from 'dotenv';
import type { NodePgDatabase } from 'drizzle-orm/node-postgres';
import { drizzle } from 'drizzle-orm/node-postgres';
import { Client } from 'pg';
import { afterEach, beforeEach } from 'vitest';

dotenv.config({ path: '.env.local', override: true });

if (process.env.TEST_DATABASE_URL === undefined) {
  throw new Error(
    'TEST_DATABASE_URL is undefined. Make sure to set it in the environment'
  );
}

const client = new Client({ connectionString: process.env.TEST_DATABASE_URL });
await client.connect();
const baseDb = drizzle(client);

class TestCleanupRollback extends Error {
  constructor() {
    super('TEST_CLEANUP_ROLLBACK');
    this.name = 'TestCleanupRollback';
  }
}

let testDb: NodePgDatabase;
let endTransaction: () => void;

beforeEach(async () => {
  let txReady: () => void;
  const txReadyPromise = new Promise<void>((resolve) => {
    txReady = resolve;
  });

  baseDb
    .transaction(async (tx) => {
      testDb = tx;
      txReady();

      await new Promise<void>((resolve) => {
        endTransaction = resolve;
      });

      throw new TestCleanupRollback();
    })
    .catch((error) => {
      if (!(error instanceof TestCleanupRollback)) {
        throw error;
      }
    });

  await txReadyPromise;
});

afterEach(() => {
  endTransaction();
});

export { testDb as db };

export const baseUser = {
  email: 'frog@example.com',
  name: 'Kermit',
} as const;

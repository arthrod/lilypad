import * as dotenv from 'dotenv';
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
export const db = drizzle(client);

beforeEach(async () => {
  await client.query('BEGIN');
});

afterEach(async () => {
  await client.query('ROLLBACK');
});

export const baseUser = {
  email: 'frog@example.com',
  name: 'Kermit',
} as const;

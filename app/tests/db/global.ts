import * as dotenv from 'dotenv';
import { drizzle } from 'drizzle-orm/node-postgres';
import { migrate } from 'drizzle-orm/node-postgres/migrator';
import pkg from 'pg';
const { Pool } = pkg;

export default async function globalSetup() {
  dotenv.config({ path: '.env.local', override: true });

  if (process.env.TEST_DATABASE_URL === undefined) {
    throw new Error(
      'TEST_DATABASE_URL is undefined. Make sure to set it in the environment'
    );
  }

  const pool = new Pool({ connectionString: process.env.TEST_DATABASE_URL });
  const db = drizzle(pool);

  await migrate(db, { migrationsFolder: 'db/migrations' });

  await pool.end();
}

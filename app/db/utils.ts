import { neon } from '@neondatabase/serverless';
import {
  drizzle as drizzleNeon,
  type NeonHttpDatabase,
} from 'drizzle-orm/neon-http';
import {
  drizzle as drizzleNodePg,
  type NodePgDatabase,
} from 'drizzle-orm/node-postgres';
import { Pool } from 'pg';
import { type Database } from './types';

export function createNeonDbConnection(databaseUrl: string): NeonHttpDatabase {
  const sql = neon(databaseUrl);
  return drizzleNeon(sql);
}

export function createPostgresDbConnection(
  databaseUrl: string
): NodePgDatabase {
  const pool = new Pool({ connectionString: databaseUrl });
  return drizzleNodePg(pool);
}

export function createDbConnection(databaseUrl: string): Database {
  if (databaseUrl.includes('neon.tech') || databaseUrl.includes('neon.dev')) {
    return createNeonDbConnection(databaseUrl);
  }
  return createPostgresDbConnection(databaseUrl);
}

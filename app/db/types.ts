import { type NeonHttpDatabase } from 'drizzle-orm/neon-http';
import { type NodePgDatabase } from 'drizzle-orm/node-postgres';

export type Database = NodePgDatabase | NeonHttpDatabase;

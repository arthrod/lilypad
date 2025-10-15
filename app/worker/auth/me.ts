import { getUserOrganizations } from '@/db/operations';
import type { User } from '@/db/schema';
import type { Database } from '@/db/types';
import type { Environment } from '@/worker/environment';
import type { Context } from 'hono';

export async function handleMe(
  c: Context<{
    Bindings: Environment;
    Variables: { db: Database; user: User };
  }>
): Promise<Response> {
  try {
    const user = c.get('user');
    const db = c.get('db');

    const organizations = await getUserOrganizations(db, user.id);

    return c.json({
      success: true,
      user: {
        id: user.id,
        email: user.email,
        name: user.name,
        organizations: organizations.map((org) => ({
          id: org.id,
          name: org.name,
          role: org.role,
        })),
      },
    });
  } catch (error) {
    console.error('Error in handleMe:', error);
    return c.json(
      {
        success: false,
        error: 'Internal server error',
      },
      500
    );
  }
}

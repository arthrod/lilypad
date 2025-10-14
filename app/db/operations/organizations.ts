import {
  organizationMemberships,
  organizations,
  type NewOrganization,
  type Organization,
  type OrganizationMembership,
} from '@/db/schema';
import type { Database } from '@/db/types';
import { and, eq } from 'drizzle-orm';

export async function createOrganization(
  db: Database,
  organizationInfo: Omit<NewOrganization, 'id' | 'createdAt' | 'updatedAt'>,
  userId: string
): Promise<{ organization: Organization; membership: OrganizationMembership }> {
  try {
    const [organization] = await db
      .insert(organizations)
      .values(organizationInfo)
      .returning();

    const [membership] = await db
      .insert(organizationMemberships)
      .values({
        userId,
        organizationId: organization.id,
        role: 'OWNER',
      })
      .returning();

    return { organization, membership };
  } catch (error) {
    console.error('Error creating organization:', error);
    throw error;
  }
}

export async function getOrganizationByName(
  db: Database,
  name: string
): Promise<Organization | null> {
  const [organization] = await db
    .select()
    .from(organizations)
    .where(eq(organizations.name, name))
    .limit(1);

  return organization || null;
}

export async function getOrganizationById(
  db: Database,
  id: string
): Promise<Organization | null> {
  const [organization] = await db
    .select()
    .from(organizations)
    .where(eq(organizations.id, id))
    .limit(1);

  return organization || null;
}

export async function getUserOrganizations(
  db: Database,
  userId: string
): Promise<Array<Organization & { role: string }>> {
  const results = await db
    .select({
      id: organizations.id,
      name: organizations.name,
      supportServices: organizations.supportServices,
      createdAt: organizations.createdAt,
      updatedAt: organizations.updatedAt,
      role: organizationMemberships.role,
    })
    .from(organizationMemberships)
    .innerJoin(
      organizations,
      eq(organizationMemberships.organizationId, organizations.id)
    )
    .where(eq(organizationMemberships.userId, userId));

  return results;
}

export async function getUserOrganizationMembership(
  db: Database,
  userId: string,
  organizationId: string
): Promise<OrganizationMembership | null> {
  const [membership] = await db
    .select()
    .from(organizationMemberships)
    .where(
      and(
        eq(organizationMemberships.userId, userId),
        eq(organizationMemberships.organizationId, organizationId)
      )
    )
    .limit(1);

  return membership || null;
}

export async function deleteOrganization(
  db: Database,
  organizationId: string
): Promise<void> {
  try {
    // Delete organization memberships first (foreign key constraint)
    await db
      .delete(organizationMemberships)
      .where(eq(organizationMemberships.organizationId, organizationId));

    await db.delete(organizations).where(eq(organizations.id, organizationId));
  } catch (error) {
    console.error('Error deleting organization:', error);
    throw error;
  }
}

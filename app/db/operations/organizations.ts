import {
  organizationMemberships,
  organizations,
  type NewOrganization,
  type Organization,
  type OrganizationMembership,
  type PublicOrganizationWithMembership,
} from '@/db/schema';
import type { Database } from '@/db/types';
import { and, eq } from 'drizzle-orm';

export async function createOrganization(
  db: Database,
  organizationInfo: Omit<NewOrganization, 'id' | 'createdAt' | 'updatedAt'>,
  userId: string
): Promise<{ organization: Organization; membership: OrganizationMembership }> {
  return await db.transaction(async (tx) => {
    const [organization] = await tx
      .insert(organizations)
      .values(organizationInfo)
      .returning();

    const [membership] = await tx
      .insert(organizationMemberships)
      .values({
        userId,
        organizationId: organization.id,
        role: 'OWNER',
      })
      .returning();

    return { organization, membership };
  });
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
): Promise<PublicOrganizationWithMembership[]> {
  const results = await db
    .select({
      id: organizations.id,
      name: organizations.name,
      supportServices: organizations.supportServices,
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
  await db.transaction(async (tx) => {
    // Delete organization memberships first (foreign key constraint)
    await tx
      .delete(organizationMemberships)
      .where(eq(organizationMemberships.organizationId, organizationId));

    await tx.delete(organizations).where(eq(organizations.id, organizationId));
  });
}

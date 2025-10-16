import { baseUser, db, mockTransactionMethod } from '@/tests/db';
import { beforeEach, describe, expect, it } from 'vitest';
import {
  createOrganization,
  deleteOrganization,
  getOrganizationById,
  getOrganizationByName,
  getUserOrganizationMembership,
  getUserOrganizations,
} from './organizations';
import { createOrUpdateUser } from './users';

describe('Organization Operations', () => {
  let testUserId: string;
  let uniqueSuffix: string;

  beforeEach(async () => {
    const user = await createOrUpdateUser(db, baseUser);
    testUserId = user!.id;
    uniqueSuffix = Date.now().toString();
  });

  describe('createOrganization', () => {
    it('should create an organization and membership', async () => {
      const result = await createOrganization(
        db,
        { name: `Test Organization ${uniqueSuffix}` },
        testUserId
      );

      expect(result.organization).toBeDefined();
      expect(result.organization.name).toBe(
        `Test Organization ${uniqueSuffix}`
      );
      expect(result.membership).toBeDefined();
      expect(result.membership.userId).toBe(testUserId);
      expect(result.membership.organizationId).toBe(result.organization.id);
      expect(result.membership.role).toBe('OWNER');
    });

    it('should fail when creating organization with duplicate name', async () => {
      const orgName = `Duplicate Org ${uniqueSuffix}`;
      await createOrganization(db, { name: orgName }, testUserId);

      await expect(
        createOrganization(db, { name: orgName }, testUserId)
      ).rejects.toThrow();
    });

    describe('transaction error handling', () => {
      it('should throw when first step (insert organization) fails', async () => {
        const txSpy = mockTransactionMethod(db, 'insert', {
          1: () => {
            throw new Error('Failed to insert organization');
          },
        });

        await expect(
          createOrganization(
            db,
            { name: `Error Test 1 ${uniqueSuffix}` },
            testUserId
          )
        ).rejects.toThrow('Failed to insert organization');

        txSpy.mockRestore();
      });

      it('should rollback when second step (insert membership) fails', async () => {
        const orgName = `Error Test 2 ${uniqueSuffix}`;
        const txSpy = mockTransactionMethod(db, 'insert', {
          2: () => {
            throw new Error('Failed to insert membership');
          },
        });

        await expect(
          createOrganization(db, { name: orgName }, testUserId)
        ).rejects.toThrow('Failed to insert membership');

        // Verify organization was not created due to transaction rollback
        const after = await getOrganizationByName(db, orgName);
        expect(after).toBeNull();

        txSpy.mockRestore();
      });
    });
  });

  describe('getOrganizationByName', () => {
    it('should retrieve organization by name', async () => {
      const orgName = `Find By Name ${uniqueSuffix}`;
      const { organization } = await createOrganization(
        db,
        { name: orgName },
        testUserId
      );

      const found = await getOrganizationByName(db, orgName);
      expect(found).toBeDefined();
      expect(found!.id).toBe(organization.id);
    });

    it('should return null for non-existent organization', async () => {
      const found = await getOrganizationByName(db, 'Non Existent');
      expect(found).toBeNull();
    });
  });

  describe('getOrganizationById', () => {
    it('should retrieve organization by id', async () => {
      const orgName = `Find By ID ${uniqueSuffix}`;
      const { organization } = await createOrganization(
        db,
        { name: orgName },
        testUserId
      );

      const found = await getOrganizationById(db, organization.id);
      expect(found).toBeDefined();
      expect(found!.name).toBe(orgName);
    });

    it('should return null for non-existent id', async () => {
      const found = await getOrganizationById(
        db,
        '00000000-0000-0000-0000-000000000000'
      );
      expect(found).toBeNull();
    });
  });

  describe('getUserOrganizations', () => {
    it('should retrieve all organizations for a user', async () => {
      await createOrganization(
        db,
        { name: `Org 1 ${uniqueSuffix}` },
        testUserId
      );
      await createOrganization(
        db,
        { name: `Org 2 ${uniqueSuffix}` },
        testUserId
      );

      const orgs = await getUserOrganizations(db, testUserId);
      expect(orgs).toHaveLength(2);
      expect(orgs[0].role).toBe('OWNER');
      expect(orgs[1].role).toBe('OWNER');
    });

    it('should return empty array for user with no organizations', async () => {
      const orgs = await getUserOrganizations(db, testUserId);
      expect(orgs).toHaveLength(0);
    });
  });

  describe('getUserOrganizationMembership', () => {
    it('should retrieve user membership for an organization', async () => {
      const { organization } = await createOrganization(
        db,
        { name: `Membership Test ${uniqueSuffix}` },
        testUserId
      );

      const membership = await getUserOrganizationMembership(
        db,
        testUserId,
        organization.id
      );

      expect(membership).toBeDefined();
      expect(membership!.userId).toBe(testUserId);
      expect(membership!.organizationId).toBe(organization.id);
      expect(membership!.role).toBe('OWNER');
    });

    it('should return null when user is not a member', async () => {
      const { organization } = await createOrganization(
        db,
        { name: `Non Member Test ${uniqueSuffix}` },
        testUserId
      );

      const otherUser = await createOrUpdateUser(db, {
        email: `other-${uniqueSuffix}@test.com`,
        name: 'Other User',
      });

      const membership = await getUserOrganizationMembership(
        db,
        otherUser!.id,
        organization.id
      );

      expect(membership).toBeNull();
    });

    it('should return null for non-existent organization', async () => {
      const membership = await getUserOrganizationMembership(
        db,
        testUserId,
        '00000000-0000-0000-0000-000000000000'
      );

      expect(membership).toBeNull();
    });
  });

  describe('deleteOrganization', () => {
    it('should delete an organization and its memberships', async () => {
      const { organization } = await createOrganization(
        db,
        { name: `Delete Test ${uniqueSuffix}` },
        testUserId
      );

      await deleteOrganization(db, organization.id);

      const found = await getOrganizationById(db, organization.id);
      expect(found).toBeNull();
    });

    it('should not throw when deleting non-existent organization', async () => {
      await expect(
        deleteOrganization(db, '00000000-0000-0000-0000-000000000000')
      ).resolves.not.toThrow();
    });

    describe('transaction error handling', () => {
      it('should throw when first step (delete memberships) fails', async () => {
        const { organization } = await createOrganization(
          db,
          { name: `Error Test 1 ${uniqueSuffix}` },
          testUserId
        );

        const txSpy = mockTransactionMethod(db, 'delete', {
          1: () => {
            throw new Error('Failed to delete memberships');
          },
        });

        await expect(deleteOrganization(db, organization.id)).rejects.toThrow(
          'Failed to delete memberships'
        );

        txSpy.mockRestore();
      });

      it('should rollback when second step (delete organization) fails', async () => {
        const { organization } = await createOrganization(
          db,
          { name: `Error Test 2 ${uniqueSuffix}` },
          testUserId
        );

        const txSpy = mockTransactionMethod(db, 'delete', {
          2: () => {
            throw new Error('Failed to delete organization');
          },
        });

        await expect(deleteOrganization(db, organization.id)).rejects.toThrow(
          'Failed to delete organization'
        );

        // Verify organization still exists due to transaction rollback
        const after = await getOrganizationById(db, organization.id);
        expect(after).toStrictEqual(organization);

        txSpy.mockRestore();
      });
    });
  });
});

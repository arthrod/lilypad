import {
  createOrganization,
  createOrUpdateUser,
  createSession,
} from '@/db/operations';
import { testApp } from '@/tests/api/setup';
import { baseUser, db } from '@/tests/db';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ErrorResponse } from '../shared/schemas';
import type {
  CreateOrganizationResponse,
  ListOrganizationsResponse,
} from './schemas';

// Mock the dbMiddleware to use our test db instance
vi.mock('@/db/middleware', () => ({
  dbMiddleware: async (c: any, next: any) => {
    c.set('db', db);
    await next();
  },
}));

describe('Organization Handlers', () => {
  let testUserId: string;
  let sessionId: string;
  let uniqueSuffix: string;

  beforeEach(async () => {
    const user = await createOrUpdateUser(db, baseUser);
    testUserId = user!.id;
    uniqueSuffix = Date.now().toString();
    sessionId = (await createSession(db, testUserId))!;
  });

  describe('POST /api/organizations', () => {
    it('should create an organization with valid data', async () => {
      const res = await testApp.request(
        '/api/organizations',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Cookie: `session=${sessionId}`,
          },
          body: JSON.stringify({
            name: `Test Organization ${uniqueSuffix}`,
          }),
        },
        {}
      );

      expect(res.status).toBe(200);
      expect(res.headers.get('Content-Type')).toContain('application/json');

      const response = (await res.json()) as CreateOrganizationResponse;
      expect(response.success).toBe(true);
      expect(response.organization).toBeDefined();
      expect(response.organization!.name).toBe(
        `Test Organization ${uniqueSuffix}`
      );
      expect(response.organization!.role).toBe('OWNER');
      expect(response.organization!.id).toBeDefined();
    });

    it('should return 400 when organization name already exists', async () => {
      const orgName = `Duplicate Org ${uniqueSuffix}`;
      await createOrganization(db, { name: orgName }, testUserId);

      const res = await testApp.request(
        '/api/organizations',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Cookie: `session=${sessionId}`,
          },
          body: JSON.stringify({
            name: orgName,
          }),
        },
        {}
      );

      expect(res.status).toBe(400);
      const response = (await res.json()) as ErrorResponse;
      expect(response.success).toBe(false);
      expect(response.error).toBe(
        'An organization with this name already exists'
      );
    });

    it('should return 500 when database error occurs', async () => {
      const consoleSpy = vi
        .spyOn(console, 'error')
        .mockImplementation(() => {});

      const dbSpy = vi.spyOn(db, 'insert').mockImplementationOnce(() => {
        throw new Error('Database connection failed');
      });

      const res = await testApp.request(
        '/api/organizations',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Cookie: `session=${sessionId}`,
          },
          body: JSON.stringify({
            name: `Error Test ${uniqueSuffix}`,
          }),
        },
        {}
      );

      expect(res.status).toBe(500);
      const response = (await res.json()) as ErrorResponse;
      expect(response.success).toBe(false);
      expect(response.error).toBe('Internal server error');

      consoleSpy.mockRestore();
      dbSpy.mockRestore();
    });
  });

  describe('GET /api/organizations', () => {
    it('should list all organizations for the user', async () => {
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

      const res = await testApp.request(
        '/api/organizations',
        {
          method: 'GET',
          headers: {
            Cookie: `session=${sessionId}`,
          },
        },
        {}
      );

      expect(res.status).toBe(200);
      expect(res.headers.get('Content-Type')).toContain('application/json');

      const response = (await res.json()) as ListOrganizationsResponse;
      expect(response.success).toBe(true);
      expect(response.organizations).toHaveLength(2);
      expect(response.organizations![0].role).toBe('OWNER');
      expect(response.organizations![1].role).toBe('OWNER');
    });

    it('should return 500 when database error occurs', async () => {
      const consoleSpy = vi
        .spyOn(console, 'error')
        .mockImplementation(() => {});

      const operations = await import('@/db/operations');
      const getUserOrgsSpy = vi
        .spyOn(operations, 'getUserOrganizations')
        .mockImplementation(() => {
          throw new Error('Database connection failed');
        });

      const res = await testApp.request(
        '/api/organizations',
        {
          method: 'GET',
          headers: {
            Cookie: `session=${sessionId}`,
          },
        },
        {}
      );

      expect(res.status).toBe(500);
      const response = (await res.json()) as ErrorResponse;
      expect(response.success).toBe(false);
      expect(response.error).toBe('Internal server error');

      consoleSpy.mockRestore();
      getUserOrgsSpy.mockRestore();
    });
  });

  describe('DELETE /api/organizations/:organizationId', () => {
    it('should delete an organization successfully', async () => {
      const { organization } = await createOrganization(
        db,
        { name: `Delete Test ${uniqueSuffix}` },
        testUserId
      );

      const res = await testApp.request(
        `/api/organizations/${organization.id}`,
        {
          method: 'DELETE',
          headers: {
            Cookie: `session=${sessionId}`,
          },
        },
        {}
      );

      expect(res.status).toBe(200);
      expect(res.headers.get('Content-Type')).toContain('application/json');

      const response = (await res.json()) as { success: boolean };
      expect(response.success).toBe(true);
    });

    it('should return 404 when organization does not exist', async () => {
      const res = await testApp.request(
        '/api/organizations/00000000-0000-0000-0000-000000000000',
        {
          method: 'DELETE',
          headers: {
            Cookie: `session=${sessionId}`,
          },
        },
        {}
      );

      expect(res.status).toBe(404);
      const response = (await res.json()) as ErrorResponse;
      expect(response.success).toBe(false);
      expect(response.error).toBe('Organization not found');
    });

    it('should return 500 when database error occurs', async () => {
      const consoleSpy = vi
        .spyOn(console, 'error')
        .mockImplementation(() => {});

      const dbSpy = vi.spyOn(db, 'delete').mockImplementationOnce(() => {
        throw new Error('Database connection failed');
      });

      const { organization } = await createOrganization(
        db,
        { name: `Error Delete Test ${uniqueSuffix}` },
        testUserId
      );

      const res = await testApp.request(
        `/api/organizations/${organization.id}`,
        {
          method: 'DELETE',
          headers: {
            Cookie: `session=${sessionId}`,
          },
        },
        {}
      );

      expect(res.status).toBe(500);
      const response = (await res.json()) as ErrorResponse;
      expect(response.success).toBe(false);
      expect(response.error).toBe('Internal server error');

      consoleSpy.mockRestore();
      dbSpy.mockRestore();
    });
  });
});

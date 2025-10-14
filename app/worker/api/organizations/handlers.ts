import {
  createOrganization,
  deleteOrganization,
  getOrganizationById,
  getOrganizationByName,
  getUserOrganizationMembership,
  getUserOrganizations,
} from '@/db/operations';
import type { User } from '@/db/schema';
import type { Database } from '@/db/types';
import type { Environment } from '@/worker/environment';
import type { Context } from 'hono';
import type { ErrorResponse } from '../shared/schemas';
import type {
  CreateOrganizationRequest,
  CreateOrganizationResponse,
  ListOrganizationsResponse,
} from './schemas';

export async function handleCreateOrganization(
  c: Context<{
    Bindings: Environment;
    Variables: {
      db: Database;
      user: User;
    };
  }>
): Promise<Response> {
  try {
    const user = c.get('user');
    const db = c.get('db');
    const body = await c.req.json<CreateOrganizationRequest>();

    // Validate organization name is provided
    if (!body.name || body.name.trim().length === 0) {
      const errorResponse: ErrorResponse = {
        success: false,
        error: 'Organization name is required',
      };
      return c.json(errorResponse, 400);
    }

    // Check if organization name already exists
    const existing = await getOrganizationByName(db, body.name);
    if (existing) {
      const errorResponse: ErrorResponse = {
        success: false,
        error: 'An organization with this name already exists',
      };
      return c.json(errorResponse, 400);
    }

    // Create the organization
    const { organization, membership } = await createOrganization(
      db,
      { name: body.name },
      user.id
    );

    const response: CreateOrganizationResponse = {
      success: true,
      organization: {
        id: organization.id,
        name: organization.name,
        supportServices: organization.supportServices,
        role: membership.role,
      },
    };
    return c.json(response);
  } catch (error) {
    console.error('Error creating organization:', error);
    const errorResponse: ErrorResponse = {
      success: false,
      error: 'Internal server error',
    };
    return c.json(errorResponse, 500);
  }
}

export async function handleListOrganizations(
  c: Context<{
    Bindings: Environment;
    Variables: {
      db: Database;
      user: User;
    };
  }>
): Promise<Response> {
  try {
    const user = c.get('user');
    const db = c.get('db');

    const organizations = await getUserOrganizations(db, user.id);

    const response: ListOrganizationsResponse = {
      success: true,
      organizations,
    };
    return c.json(response);
  } catch (error) {
    console.error('Error listing organizations:', error);
    const errorResponse: ErrorResponse = {
      success: false,
      error: 'Internal server error',
    };
    return c.json(errorResponse, 500);
  }
}

export async function handleDeleteOrganization(
  c: Context<{
    Bindings: Environment;
    Variables: {
      db: Database;
      user: User;
    };
  }>
): Promise<Response> {
  try {
    const db = c.get('db');
    const user = c.get('user');
    const { organizationId } = c.req.param();

    const organization = await getOrganizationById(db, organizationId);
    if (!organization) {
      const errorResponse: ErrorResponse = {
        success: false,
        error: 'Organization not found',
      };
      return c.json(errorResponse, 404);
    }

    const membership = await getUserOrganizationMembership(
      db,
      user.id,
      organizationId
    );
    if (!membership) {
      return c.json(
        {
          success: false,
          error: 'You are not a member of this organization',
        },
        403
      );
    }

    if (membership.role !== 'OWNER') {
      return c.json(
        {
          success: false,
          error: 'Only organization owners can delete the organization',
        },
        403
      );
    }

    await deleteOrganization(db, organizationId);

    return c.json({
      success: true,
    });
  } catch (error) {
    console.error('Error deleting organization:', error);
    const errorResponse: ErrorResponse = {
      success: false,
      error: 'Internal server error',
    };
    return c.json(errorResponse, 500);
  }
}

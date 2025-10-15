# File Structure

This document outlines the codebase structure for the Lilypad monorepo, which contains both the full-stack application and client SDKs.

## Overview

```text
lilypad/
├── app/            # Full-stack Lilypad application
├── sdks/           # Client SDKs for different languages
├── scripts/        # Build and utility scripts (used across workspaces)
├── docs/           # Monorepo documentation
├── .github/        # GitHub Actions workflows
└── [config files]  # Monorepo-level configuration
```

## Monorepo Structure with Bun Workspaces

Lilypad uses **Bun workspaces** to manage multiple packages in a single repository. This provides several key benefits:

### Benefits of Bun Workspaces

1. **Unified Dependency Management**: All packages share a single `bun.lock` file at the root, ensuring consistent dependency versions across the monorepo and faster installs through deduplication.

2. **Simplified Script Orchestration**: The root `package.json` provides convenient passthrough commands to run scripts in any workspace (e.g., `bun run dev` runs the app, `bun run test:python-sdk` tests the Python SDK).

3. **Efficient Development Workflow**: Install dependencies once at the root with `bun install`, and all workspaces are automatically linked and ready to use.

4. **Isolation with Integration**: Each workspace (`app/`, `sdks/typescript/`) has its own `package.json` and can be developed independently, while still benefiting from shared tooling and infrastructure.

5. **Easier CI/CD**: GitHub Actions can detect changes in specific workspaces and run targeted jobs (e.g., only test the app if app files changed).

### Workspace Configuration

The root `package.json` defines workspaces:

```json
{
  "workspaces": ["app", "sdks/typescript"]
}
```

Note: The Python SDK (`sdks/python/`) uses its own package manager (`uv`) and is not part of the Bun workspace, but can still be managed through root-level passthrough scripts.

## Application (`app/`)

The full-stack React application deployed on Cloudflare Workers, containing frontend, backend, database utilities, and all app-specific tooling.

```text
app/
├── src/               # Frontend React application
├── worker/            # Backend Cloudflare Workers
├── db/                # Database configuration
├── public/            # Static assets
├── docker/            # Docker development environment
├── tests/             # Test configuration and utilities
├── package.json       # App-specific dependencies and scripts
├── tsconfig.json      # TypeScript configuration
├── vite.config.ts     # Vite build configuration
├── vitest.config.ts   # Test runner configuration
├── wrangler.toml      # Cloudflare Workers deployment config
├── eslint.config.ts   # ESLint configuration
├── drizzle.config.ts  # Database ORM configuration
├── components.json    # ShadCN component configuration
└── index.html         # HTML entry point
```

### Frontend (`app/src/`)

The React single-page application that provides the user interface and client-side functionality.

```text
src/
├── api/                              # API client utilities
│   ├── auth/                           # Authentication API endpoints
│   │   ├── index.ts                      # Auth API exports
│   │   ├── logout.ts                     # Logout endpoint
│   │   └── status.ts                     # Auth status endpoint
│   ├── organizations/                  # Organization API endpoints
│   │   ├── index.ts                      # Organization API exports
│   │   ├── create.ts                     # Create organization endpoint
│   │   └── delete.ts                     # Delete organization endpoint
│   ├── client.ts                       # HTTP client configuration
│   └── index.ts                        # API exports
├── components/                       # React components
│   ├── ui/                             # ShadCN UI component library
│   │   ├── alert-dialog.tsx              # ShadCN AlertDialog component
│   │   ├── button.tsx                    # ShadCN Button component
│   │   └── card.tsx                      # ShadCN Card component
│   ├── home-page.tsx                   # Home page component
│   ├── login-page.tsx                  # Login page component
│   ├── protected.tsx                   # Protected route wrapper
│   ├── create-organization-page.tsx    # Organization creation page
│   └── delete-button.tsx               # Reusable delete confirmation button
├── contexts/                         # React context providers
│   ├── auth.tsx                        # Authentication context and utilities
│   └── organization.tsx                # Organization context and redirect logic
├── lib/                              # Shared utilities
│   ├── utils.ts                        # Common helper functions (includes ShadCN utils)
│   └── organization-utils.ts           # Organization name generation utilities
├── routes/                           # TanStack Router pages
│   ├── __root.tsx                      # Root layout with AuthProvider and OrganizationProvider
│   ├── index.tsx                       # Home page route
│   └── create-organization.tsx         # Organization creation route
├── styles/                           # CSS and styling
│   └── globals.css                     # Global styles with Tailwind
├── main.tsx                          # React app entry point
├── reportWebVitals.ts                # Performance monitoring
└── routeTree.gen.ts                  # Auto-generated route tree
```

**Tooling Choices**:

- **React 19**: Modern React features and performance improvements
- **TanStack Router**: File-based routing with type-safe navigation
- **TanStack Query**: Server state management with caching and synchronization
- **TanStack Form**: Type-safe form management with Zod validation
- **Tailwind CSS v4**: Utility-first CSS with Vite plugin integration
- **ShadCN**: Component library built on Tailwind CSS and Radix UI primitives

### Backend (`app/worker/`)

The serverless backend running on Cloudflare Workers that handles API requests and authentication.

```text
worker/
├── api/                       # API handlers
│   ├── organizations/           # Organization management feature
│   │   ├── routes.ts              # Organization route definitions
│   │   ├── schemas.ts             # Organization Zod schemas
│   │   └── handlers.ts            # Organization handler implementation
│   ├── traces/                  # OpenTelemetry traces feature
│   │   ├── routes.ts              # Traces route definitions
│   │   ├── schemas.ts             # Traces Zod schemas
│   │   └── handlers.ts            # Traces handler implementation
│   ├── index.ts                 # API route handlers
│   └── router.ts                # API router configuration
├── auth/                      # Authentication handlers
│   ├── middleware/              # Auth middleware
│   │   ├── index.ts               # Middleware exports
│   │   └── session.ts             # Session middleware
│   ├── oauth/                   # OAuth providers
│   │   ├── providers/             # OAuth provider implementations
│   │   │   ├── github.ts            # GitHub OAuth
│   │   │   ├── google.ts            # Google OAuth
│   │   │   └── index.ts             # Provider exports
│   │   ├── callback.ts            # OAuth callback handler
│   │   ├── index.ts               # OAuth exports
│   │   ├── initiate.ts            # OAuth initiation
│   │   ├── proxy-callback.ts      # OAuth proxy callback
│   │   └── types.ts               # OAuth type definitions
│   ├── index.ts                 # Auth route handlers
│   ├── logout.ts                # Logout handler
│   ├── me.ts                    # User info endpoint
│   ├── router.ts                # Auth router configuration
│   └── utils.ts                 # Auth utilities
├── health/                    # Health check feature
│   ├── routes.ts                # Health route definitions
│   ├── schemas.ts               # Health Zod schemas
│   └── handlers.ts              # Health handler implementation
├── app.ts                     # Main application setup and configuration
├── app.test.ts                # Application tests
├── environment.ts             # Environment configuration
├── index.ts                   # Main worker entry point
├── middleware.ts              # Global middleware configuration
└── middleware.test.ts         # Middleware tests
```

**Tooling Choices**:

- **Hono**: Lightweight web framework with excellent TypeScript support
- **@hono/zod-openapi**: OpenAPI integration with Zod schema validation
- **Zod**: TypeScript-first schema validation for API endpoints
- **Cloudflare Workers**: Global edge deployment with automatic scaling
- **OAuth Integration**: GitHub and Google authentication with production URLs

### Database (`app/db/`)

Shared database utilities, schema definitions, and operations used by both frontend and backend.

```text
db/
├── index.ts                          # Main database exports
├── middleware.ts                     # Hono middleware for database connections
├── middleware.test.ts                # Database middleware tests
├── utils.ts                          # Database connection utilities
├── utils.test.ts                     # Database utility tests
├── migrations/                       # Database migrations
│   ├── 0000_users_organizations.sql    # Initial user/org tables
│   ├── 0001_auth_sessions.sql          # Authentication sessions
│   └── meta/                           # Migration metadata
│       ├── 0000_snapshot.json            # Migration snapshots...
│       ├── 0001_snapshot.json            # ...
│       └── _journal.json                 # Migration journal
├── operations/                       # Database operations
│   ├── index.ts                        # Operations exports
│   ├── organizations.ts                # Organization operations
│   ├── organizations.test.ts           # Organization operations tests
│   ├── sessions.ts                     # Session operations
│   ├── sessions.test.ts                # Session operations tests
│   ├── users.ts                        # User-related operations
│   └── users.test.ts                   # User operations tests
├── schema/                           # Database schema definitions
│   ├── index.ts                        # Schema exports and types
│   ├── users.ts                        # User table schema (includes AuthenticatedUser type)
│   ├── organizations.ts                # Organization table schema
│   ├── organization-memberships.ts     # Membership table schema
│   ├── sessions.ts                     # Session table schema
│   └── user-consents.ts                # User consent table schema
└── types.ts                          # Database type definitions
```

**Tooling Choices**:

- **Drizzle ORM**: Type-safe SQL toolkit with PostgreSQL support
- **postgres-js**: PostgreSQL client for Node.js
- **ParadeDB with `pg_search`**: Enhanced PostgreSQL with full-text search capabilities
- **Neon**: Serverless PostgreSQL hosting for production
- **Schema-first design**: Organized table definitions with proper foreign key relationships
- **Migration system**: Version-controlled database schema changes
- **Vitest**: Test runner with comprehensive test coverage and isolated test environment

### Static Assets (`app/public/`)

Static files served directly by Cloudflare Workers without processing.

```text
public/
├── fonts/         # Custom fonts
├── icons/         # App icons and favicons
├── manifest.json  # PWA manifest
└── robots.txt     # SEO configuration
```

**Tooling Choices**:

- **Cloudflare Workers**: Direct static file serving with global CDN
- **PWA Support**: Progressive web app configuration with manifest.json

### Development Environment (`app/docker/`)

Local development environment with containerized services.

```text
docker/          # All things Docker
├── compose.yml    # Docker Compose configuration
└── data/          # PostgreSQL data directory (generated)
```

**Tooling Choices**:

- **Docker Compose**: Local PostgreSQL development environment
- **ParadeDB**: Enhanced PostgreSQL with full-text search capabilities for local development

### Tests (`app/tests/`)

Global test configuration and setup files.

```text
tests/
├── db/                # Database-specific test utilities
│   ├── global.ts        # Global database test setup
│   ├── index.ts         # Database test exports
│   ├── middleware.ts    # Database middleware test utilities
│   └── setup.ts         # Database test setup
└── setup.ts           # Global test setup and configuration
```

## Client SDKs (`sdks/`)

Client SDKs for interacting with the Lilypad API, combining auto-generated and manually written code.

```text
sdks/
├── fern/                                     # Fern configuration and OpenAPI specs
│   ├── fern.config.json                         # Fern CLI configuration
│   ├── generators.yml                           # SDK generator configuration
│   ├── openapi.json                             # OpenAPI specification (generated)
│   └── openapi-overrides.yml                    # SDK method name overrides
├── python/                                   # Python SDK
│   ├── src/                                     # All source files
│   │   └── lilypad/                               # The `lilypad-sdk` package (imported as `from lilypad ...`)
│   │       ├── _generated/                          # Generated by Fern (DO NOT MODIFY MANUALLY)
│   │       ├── _internal/                           # Internal utilities
│   │       │   ├── otel/                              # OpenTelemetry instrumentation
│   │       │   │   ├── __init__.py                      # OTel exports
│   │       │   │   ├── _utils.py                        # OTel utilities
│   │       │   │   ├── anthropic.py                     # Anthropic instrumentation
│   │       │   │   ├── base_instrumentor.py             # Base class for shared LLM OTel instrumentation implementation details
│   │       │   │   ├── openai.py                        # OpenAI instrumentation
│   │       │   │   ├── stream_wrappers.py               # Shared utilities for instrumenting streams
│   │       │   │   └── types.py                         # OTel type definitions
│   │       │   ├── errors.py                          # Custom error classes
│   │       │   ├── settings.py                        # SDK settings management
│   │       │   └── utils.py                           # Common internal utilities (e.g. JSON handling)
│   │       └── configuration.py                     # SDK configuration utilities
│   ├── examples/                                # Example usage scripts
│   ├── tests/                                   # SDK tests
│   └── pyproject.toml                           # Python package configuration
└── typescript/                               # TypeScript SDK
    └── package.json                             # TypeScript SDK configuration
```

**Tooling Choices**:

- **Fern**: SDK generation from OpenAPI specification
- **OpenAPI 3.1**: API specification format
- **Automatic generation**: CI/CD validation of SDK generation

## Build Scripts (`scripts/`)

Utility scripts for build and development processes used across the monorepo.

```text
scripts/
├── extract-openapi.sh  # Extract OpenAPI spec from running server
└── lint-staged.ts      # Pre-commit linting configuration
```

## Documentation (`docs/`)

Monorepo-wide documentation.

```text
docs/
└── file-structure.md  # This file
```

## GitHub Actions (`.github/`)

CI/CD workflows and GitHub configuration.

```text
.github/
├── workflows/                       # GitHub Actions workflows
│   ├── cleanup-preview.yml            # Preview cleanup workflow
│   ├── preview-deploy.yml             # Preview deployments
│   ├── lint.yml                       # Code quality checks
│   ├── test.yml                       # Test execution workflow
│   └── validate-generated-sdks.yml    # SDK generation validation
└── ISSUE_TEMPLATE/                  # Issue templates
    ├── bug-report.yml                 # Bug report template
    ├── feature-request.yml            # Feature request template
    ├── question.yml                   # Question template
    └── config.yml                     # Issue template configuration
```

**Tooling Choices**:

- **GitHub Actions**: Automated CI/CD with Cloudflare Workers deployment
- **Preview Deployments**: Automated staging environments for pull requests
- **Code Quality**: Automated linting and type checking on all PRs
- **Path Filters**: Workflows detect changes in specific workspaces (app vs SDKs) and run targeted jobs

## Configuration Files

### Root Configuration (Monorepo-level)

- **`package.json`**: Monorepo workspace configuration with passthrough scripts
- **`.prettierrc`**: Code formatting configuration (applies to all workspaces)
- **`.gitignore`**: Git ignore patterns (applies to entire monorepo)
- **`.prettierignore`**: Prettier ignore patterns
- **`.husky/pre-commit`**: Git pre-commit hooks

### App Configuration (`app/`)

- **`package.json`**: App-specific dependencies and scripts
- **`tsconfig.json`**: TypeScript configuration for the app
- **`vite.config.ts`**: Build tool configuration with path alias (`@` to app root)
- **`vitest.config.ts`**: Test runner configuration with coverage and setup
- **`wrangler.toml`**: Cloudflare Workers deployment configuration
- **`eslint.config.ts`**: Code quality rules for the app
- **`drizzle.config.ts`**: Database ORM configuration
- **`components.json`**: ShadCN component configuration

## Key Design Decisions

1. **Monorepo with Workspaces**: Using Bun workspaces to manage multiple packages (app, TypeScript SDK) with unified dependency management while maintaining isolation.

2. **App Isolation**: The full-stack application lives in `app/` as a standalone package with all its dependencies, configs, and tooling co-located.

3. **Separation of Concerns**: Within the app, frontend (`src/`), backend (`worker/`), and database (`db/`) are clearly separated.

4. **Path Aliases**: `@` configured in Vite to point to app root, enabling clean imports like `@/src`, `@/worker`, `@/db` within the app.

5. **SDK Generation**: SDKs are generated from OpenAPI spec extracted from the running app, ensuring API/SDK consistency.

6. **Passthrough Scripts**: Root `package.json` provides convenient commands that delegate to workspace-specific scripts (e.g., `bun run dev` → `bun --cwd app run dev`).

7. **Language-Specific Tooling**: Python SDK uses `uv` and is not part of the Bun workspace, but is still managed through root-level scripts.

8. **Environment-Specific Configuration**: Production OAuth URLs and CORS origins configured for `lilypad.mirascope.com`.

This structure enables independent development of the app and SDKs while maintaining deployment simplicity and unified tooling through the monorepo workspace setup.

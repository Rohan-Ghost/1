# Migrations

## Current State

No automated migration tooling exists. Schema changes are managed manually.

## DynamoDB

DynamoDB tables are created via CDK in `amplify/backend.ts` or manually in the AWS console.

### Adding a DynamoDB Table

1. Define table in `amplify/backend.ts` (or separate CDK construct).
2. Grant Lambda IAM permissions.
3. Add environment variable for table name.
4. Update `DATABASE.md` and `AI_CONTEXT.md`.

### Modifying Existing DynamoDB Schema

DynamoDB is schemaless. Add new attributes in application code. For key changes, create a new table and migrate data.

## PostgreSQL (Planned)

When the relational schema is deployed:

### Recommended Tooling

- **Alembic** (Python) or **Flyway** for versioned migrations
- Migration files in `zappora-backend/infra/migrations/`

### Migration Procedure

1. Write migration SQL against `database_schema.sql` baseline.
2. Test on local PostgreSQL or RDS dev instance.
3. Run migration in staging.
4. Verify with integration tests.
5. Apply to production during maintenance window.
6. Update `SCHEMA.md` and `CHANGELOG.md`.

### Naming Convention

```
YYYYMMDD_HHMMSS_description.sql
```

Example: `20260803_000000_add_webhook_events_table.sql`

## Data Migration: DynamoDB → PostgreSQL

When transitioning from DynamoDB to PostgreSQL:

| Phase | Action |
|-------|--------|
| 1 | Deploy PostgreSQL, run schema migration |
| 2 | Implement dual-write in Lambda handlers |
| 3 | Backfill historical data from DynamoDB |
| 4 | Switch reads to PostgreSQL |
| 5 | Disable DynamoDB writes |
| 6 | Archive DynamoDB tables |

## Rollback Policy

- Always write reversible migrations (include `DOWN` section).
- Snapshot RDS before production migrations.
- Keep DynamoDB tables for 30 days after cutover.

## Checklist for Schema Changes

- [ ] Update `database_schema.sql`
- [ ] Update `SCHEMA.md`
- [ ] Update `DATABASE.md`
- [ ] Update affected Lambda handlers
- [ ] Update `AI_CONTEXT.md` if workflow changes
- [ ] Add entry to `CHANGELOG.md`

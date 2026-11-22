from django.db import migrations


TENANT_TABLES = (
    "content_category",
    "content_tag",
    "content_media",
    "content_post",
    "content_post_tag",
    "content_report",
)

RUNTIME_DB_ROLE = "app_user"


# Composite foreign keys enforce same-tenant relationships.
# Note: `uq_*_tenant_id` unique constraints are already created in `0001_initial`.
FOREIGN_KEYS = (
    (
        "content_post",
        "fk_post_tenant_category",
        "(tenant_id, category_id)",
        "content_category",
        "(tenant_id, id)",
        "ON DELETE SET NULL (category_id)",
    ),
    (
        "content_post_tag",
        "fk_post_tag_tenant_post",
        "(tenant_id, post_id)",
        "content_post",
        "(tenant_id, id)",
        "ON DELETE CASCADE",
    ),
    (
        "content_post_tag",
        "fk_post_tag_tenant_tag",
        "(tenant_id, tag_id)",
        "content_tag",
        "(tenant_id, id)",
        "ON DELETE CASCADE",
    ),
    (
        "content_report",
        "fk_report_tenant_post",
        "(tenant_id, post_id)",
        "content_post",
        "(tenant_id, id)",
        "ON DELETE CASCADE",
    ),
)


def execute_statements(schema_editor, statements):
    """Execute SQL statements individually for easier debugging."""
    for statement in statements:
        schema_editor.execute(statement)


def build_forward_statements():
    statements = []

    # 1. Create PostgreSQL GIN full-text search index on posts.
    statements.append(
        """
        CREATE INDEX IF NOT EXISTS idx_post_fts_gin
        ON content_post
        USING GIN (
            to_tsvector(
                'english',
                coalesce(title, '') || ' ' || coalesce(excerpt, '')
            )
        );
        """
    )

    # 2. Add composite foreign keys.
    for (
        table,
        constraint,
        columns,
        reference_table,
        reference_columns,
        delete_rule,
    ) in FOREIGN_KEYS:
        statements.append(
            f"""
            ALTER TABLE {table}
            ADD CONSTRAINT {constraint}
            FOREIGN KEY {columns}
            REFERENCES {reference_table} {reference_columns}
            {delete_rule}
            DEFERRABLE INITIALLY DEFERRED;
            """
        )

    # 3. Configure grants and strict RLS.
    for table in TENANT_TABLES:
        statements.extend(
            [
                f"""
                GRANT SELECT, INSERT, UPDATE, DELETE
                ON TABLE {table}
                TO {RUNTIME_DB_ROLE};
                """,
                f"""
                ALTER TABLE {table}
                ENABLE ROW LEVEL SECURITY;
                """,
                f"""
                ALTER TABLE {table}
                FORCE ROW LEVEL SECURITY;
                """,
                f"""
                DROP POLICY IF EXISTS tenant_isolation_policy
                ON {table};
                """,
                f"""
                CREATE POLICY tenant_isolation_policy
                ON {table}
                FOR ALL
                TO {RUNTIME_DB_ROLE}
                USING (
                    tenant_id =
                    NULLIF(
                        current_setting(
                            'app.current_tenant_id',
                            true
                        ),
                        ''
                    )::uuid
                )
                WITH CHECK (
                    tenant_id =
                    NULLIF(
                        current_setting(
                            'app.current_tenant_id',
                            true
                        ),
                        ''
                    )::uuid
                );
                """,
            ]
        )

    return statements


def build_reverse_statements():
    statements = []

    # 1. Remove RLS policies and restore previous RLS state.
    for table in TENANT_TABLES:
        statements.extend(
            [
                f"""
                DROP POLICY IF EXISTS tenant_isolation_policy
                ON {table};
                """,
                f"""
                ALTER TABLE {table}
                NO FORCE ROW LEVEL SECURITY;
                """,
                f"""
                ALTER TABLE {table}
                DISABLE ROW LEVEL SECURITY;
                """,
                f"""
                REVOKE SELECT, INSERT, UPDATE, DELETE
                ON TABLE {table}
                FROM {RUNTIME_DB_ROLE};
                """,
            ]
        )

    # 2. Remove composite foreign keys.
    for table, constraint, *_ in reversed(FOREIGN_KEYS):
        statements.append(
            f"""
            ALTER TABLE {table}
            DROP CONSTRAINT IF EXISTS {constraint};
            """
        )

    # 3. Remove PostgreSQL GIN full-text search index.
    statements.append(
        """
        DROP INDEX IF EXISTS idx_post_fts_gin;
        """
    )

    return statements


def apply_rls(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    execute_statements(
        schema_editor,
        build_forward_statements(),
    )


def revert_rls(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    execute_statements(
        schema_editor,
        build_reverse_statements(),
    )


class Migration(migrations.Migration):
    atomic = True

    dependencies = [
        ("content", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            apply_rls,
            reverse_code=revert_rls,
        ),
    ]

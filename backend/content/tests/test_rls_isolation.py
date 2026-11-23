
import uuid

import pytest

from django.db import connection, transaction, DatabaseError


@pytest.mark.django_db(transaction=True)
class TestPostgresForceRLS:
    """
    Layer 3: PostgreSQL FORCE ROW LEVEL SECURITY.

    Requirements:
    - Runtime connection uses app_user.
    - app_user is not a superuser.
    - app_user does not have BYPASSRLS.
    - Migrations run using the migration owner.
    - Tenant context is transaction-local.
    - Raw SQL cannot bypass tenant isolation.
    """

    TENANT_TABLES = [
        "content_post",
        "content_category",
        "content_tag",
        "content_media",
        "content_report",
    ]

    # ------------------------------------------------------------------
    # 1. Runtime database role verification
    # ------------------------------------------------------------------

    def test_runtime_connection_is_restricted_app_user(self):
        """
        Verify that Django connects using the restricted app_user role.
        """

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    current_user,
                    rolsuper,
                    rolbypassrls
                FROM pg_roles
                WHERE rolname = current_user;
            """)

            result = cursor.fetchone()

        assert result is not None

        current_user, is_superuser, bypass_rls = result

        assert current_user == "app_user"
        assert is_superuser is False
        assert bypass_rls is False

    # ------------------------------------------------------------------
    # 2. Verify ENABLE ROW LEVEL SECURITY and FORCE ROW LEVEL SECURITY
    # ------------------------------------------------------------------

    @pytest.mark.parametrize("table_name", TENANT_TABLES)
    def test_rls_enabled_and_forced(self, table_name):
        """
        Every tenant-protected table must have:
        ENABLE ROW LEVEL SECURITY
        FORCE ROW LEVEL SECURITY
        """

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    c.relrowsecurity,
                    c.relforcerowsecurity
                FROM pg_class c
                JOIN pg_namespace n
                    ON n.oid = c.relnamespace
                WHERE n.nspname = current_schema()
                  AND c.relname = %s;
            """, [table_name])

            result = cursor.fetchone()

        assert result is not None, (
            f"Table {table_name} does not exist."
        )

        rls_enabled, force_rls = result

        assert rls_enabled is True, (
            f"ENABLE ROW LEVEL SECURITY missing on {table_name}"
        )

        assert force_rls is True, (
            f"FORCE ROW LEVEL SECURITY missing on {table_name}"
        )

    # ------------------------------------------------------------------
    # 3. Raw SQL cannot read another tenant's rows
    # ------------------------------------------------------------------

    def test_raw_sql_cannot_read_other_tenant_rows(self, tenant_setup):
        """
        Bypass Django's TenantAwareManager.

        Tenant A must only see Alpha's category.
        """

        pub_a = tenant_setup["pub_a"]

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT set_config(
                        'app.current_tenant_id',
                        %s,
                        true
                    );
                """, [str(pub_a.id)])

                cursor.execute("""
                    SELECT slug
                    FROM content_category
                    ORDER BY slug;
                """)

                rows = [row[0] for row in cursor.fetchall()]

        assert rows == ["alpha-tech"]
        assert "beta-finance" not in rows

    # ------------------------------------------------------------------
    # 4. Missing tenant context must fail closed
    # ------------------------------------------------------------------

    def test_raw_sql_without_tenant_context_returns_zero_rows(
        self,
        tenant_setup,
    ):
        """
        Verify that tenant records exist but remain invisible
        when tenant context is missing.
        """

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT set_config(
                        'app.current_tenant_id',
                        '',
                        true
                    );
                """)

                cursor.execute("""
                    SELECT COUNT(*)
                    FROM content_category;
                """)

                count = cursor.fetchone()[0]

        assert count == 0

    # ------------------------------------------------------------------
    # 5. Raw SQL cannot insert another tenant's row
    # ------------------------------------------------------------------

    def test_raw_sql_cannot_insert_other_tenant_row(self, tenant_setup):
        """
        Tenant A cannot insert a category belonging to Tenant B.

        Verify rejection specifically by the PostgreSQL
        RLS WITH CHECK policy.
        """

        pub_a = tenant_setup["pub_a"]
        pub_b = tenant_setup["pub_b"]

        with pytest.raises(DatabaseError) as exc_info:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT set_config(
                            'app.current_tenant_id',
                            %s,
                            true
                        );
                    """, [str(pub_a.id)])

                    cursor.execute("""
                        INSERT INTO content_category (
                            id,
                            tenant_id,
                            name,
                            slug,
                            description,
                            created_at,
                            updated_at
                        )
                        VALUES (
                            %s,
                            %s,
                            %s,
                            %s,
                            %s,
                            NOW(),
                            NOW()
                        );
                    """, [
                        str(uuid.uuid4()),
                        str(pub_b.id),
                        "Injected Category",
                        "injected-category",
                        "",
                    ])

        error_message = str(exc_info.value).lower()

        assert "row-level security policy" in error_message, (
            f"Expected PostgreSQL RLS rejection, "
            f"got: {exc_info.value}"
        )

    # ------------------------------------------------------------------
    # 6. Raw SQL cannot update another tenant's row
    # ------------------------------------------------------------------

    def test_raw_sql_cannot_update_other_tenant_row(self, tenant_setup):
        """
        Tenant A cannot update Tenant B's category.

        PostgreSQL USING policy must hide Tenant B's row.
        """

        pub_a = tenant_setup["pub_a"]
        cat_b = tenant_setup["cat_b"]

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT set_config(
                        'app.current_tenant_id',
                        %s,
                        true
                    );
                """, [str(pub_a.id)])

                cursor.execute("""
                    UPDATE content_category
                    SET name = %s
                    WHERE id = %s;
                """, [
                    "Hacked Category",
                    str(cat_b.id),
                ])

                affected_rows = cursor.rowcount

        assert affected_rows == 0

    # ------------------------------------------------------------------
    # 7. Raw SQL cannot delete another tenant's row
    # ------------------------------------------------------------------

    def test_raw_sql_cannot_delete_other_tenant_row(self, tenant_setup):
        """
        Tenant A cannot delete Tenant B's category.

        Verify that the record remains intact under Tenant B.
        """

        pub_a = tenant_setup["pub_a"]
        pub_b = tenant_setup["pub_b"]
        cat_b = tenant_setup["cat_b"]

        # Attempt deletion as Tenant A.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT set_config(
                        'app.current_tenant_id',
                        %s,
                        true
                    );
                """, [str(pub_a.id)])

                cursor.execute("""
                    DELETE FROM content_category
                    WHERE id = %s;
                """, [str(cat_b.id)])

                affected_rows = cursor.rowcount

        assert affected_rows == 0

        # Verify the record still exists under Tenant B.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT set_config(
                        'app.current_tenant_id',
                        %s,
                        true
                    );
                """, [str(pub_b.id)])

                cursor.execute("""
                    SELECT name
                    FROM content_category
                    WHERE id = %s;
                """, [str(cat_b.id)])

                row = cursor.fetchone()

        assert row is not None
        assert row[0] == "Beta Finance"

    # ------------------------------------------------------------------
    # 8. Transaction-local set_config resets automatically on commit
    # ------------------------------------------------------------------

    def test_set_config_is_transaction_local(self, tenant_setup):
        """
        Verify that set_config(..., true) does not leak
        tenant context into subsequent transactions.
        """

        pub_a = tenant_setup["pub_a"]

        # Transaction 1: Tenant A context.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT set_config(
                        'app.current_tenant_id',
                        %s,
                        true
                    );
                """, [str(pub_a.id)])

                cursor.execute("""
                    SELECT COUNT(*)
                    FROM content_category;
                """)

                assert cursor.fetchone()[0] == 1

        # Transaction 2: No tenant context.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT COUNT(*)
                    FROM content_category;
                """)

                assert cursor.fetchone()[0] == 0

    # ------------------------------------------------------------------
    # 9. Verify tenant context resets on the same connection
    # ------------------------------------------------------------------

    def test_transaction_local_context_same_connection(self, tenant_setup):
        """
        Verify context reset on the same PostgreSQL backend.

        temporary_connection() keeps the database connection
        open even when CONN_MAX_AGE = 0.
        """

        pub_a = tenant_setup["pub_a"]

        with connection.temporary_connection():

            # Transaction 1: Tenant A context.
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    pid_one = cursor.fetchone()[0]

                    cursor.execute("""
                        SELECT set_config(
                            'app.current_tenant_id',
                            %s,
                            true
                        );
                    """, [str(pub_a.id)])

                    cursor.execute("""
                        SELECT COUNT(*)
                        FROM content_category;
                    """)

                    assert cursor.fetchone()[0] == 1

            # Transaction 2: Context must be cleared.
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    pid_two = cursor.fetchone()[0]

                    cursor.execute("""
                        SELECT COUNT(*)
                        FROM content_category;
                    """)

                    count = cursor.fetchone()[0]

        assert pid_one == pid_two
        assert count == 0

    # ------------------------------------------------------------------
    # 10. Tenant B cannot read Tenant A's rows either
    # ------------------------------------------------------------------

    def test_raw_sql_tenant_b_only_sees_its_own_rows(self, tenant_setup):
        """
        Verify isolation in the opposite direction.

        Tenant B must only see Beta's category.
        """

        pub_b = tenant_setup["pub_b"]

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT set_config(
                        'app.current_tenant_id',
                        %s,
                        true
                    );
                """, [str(pub_b.id)])

                cursor.execute("""
                    SELECT slug
                    FROM content_category
                    ORDER BY slug;
                """)

                rows = [row[0] for row in cursor.fetchall()]

        assert rows == ["beta-finance"]
        assert "alpha-tech" not in rows

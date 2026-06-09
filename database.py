from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from time import sleep

import psycopg2
import psycopg2.extras
from flask import current_app
from werkzeug.security import generate_password_hash


def _serialize_value(value):
    if isinstance(value, Decimal):
        return float(value)
    return value


def serialize_row(row):
    return {key: _serialize_value(value) for key, value in dict(row).items()}


def serialize_rows(rows):
    return [serialize_row(row) for row in rows]


def get_connection():
    last_error = None
    for attempt in range(current_app.config["DB_CONNECT_RETRIES"] + 1):
        try:
            return psycopg2.connect(
                current_app.config["DATABASE_URL"],
                cursor_factory=psycopg2.extras.RealDictCursor,
                connect_timeout=current_app.config["DB_CONNECT_TIMEOUT"],
            )
        except psycopg2.OperationalError as exc:
            last_error = exc
            if attempt < current_app.config["DB_CONNECT_RETRIES"]:
                sleep(1)
    raise last_error


@contextmanager
def db_cursor(commit=False):
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            yield cursor
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    schema_path = Path(__file__).with_name("schema.sql")
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(schema_path.read_text())
            _migrate_tenant_columns(cursor)
            _ensure_indexes(cursor)
            _bootstrap_admin(cursor)
        conn.commit()


def _migrate_tenant_columns(cursor):
    cursor.execute(
        """
        INSERT INTO organizations (name)
        SELECT %s
        WHERE NOT EXISTS (SELECT 1 FROM organizations)
        """,
        (current_app.config["BOOTSTRAP_ORG_NAME"],),
    )
    cursor.execute("SELECT org_id FROM organizations ORDER BY org_id LIMIT 1")
    default_org_id = cursor.fetchone()["org_id"]

    cursor.execute(
        """
        ALTER TABLE frames
        ADD COLUMN IF NOT EXISTS org_id INTEGER REFERENCES organizations(org_id)
        """
    )
    cursor.execute(
        "UPDATE frames SET org_id = %s WHERE org_id IS NULL",
        (default_org_id,),
    )
    cursor.execute("ALTER TABLE frames ALTER COLUMN org_id SET NOT NULL")

    cursor.execute(
        """
        ALTER TABLE sales
        ADD COLUMN IF NOT EXISTS org_id INTEGER REFERENCES organizations(org_id)
        """
    )
    cursor.execute(
        """
        UPDATE sales
        SET org_id = COALESCE(
            (SELECT f.org_id FROM frames f WHERE f.frame_id = sales.frame_id),
            %s
        )
        WHERE org_id IS NULL
        """,
        (default_org_id,),
    )
    cursor.execute("ALTER TABLE sales ALTER COLUMN org_id SET NOT NULL")


def _bootstrap_admin(cursor):
    cursor.execute("SELECT COUNT(*) AS user_count FROM users")
    if cursor.fetchone()["user_count"] > 0:
        return

    cursor.execute("SELECT org_id FROM organizations ORDER BY org_id LIMIT 1")
    org_id = cursor.fetchone()["org_id"]
    cursor.execute(
        """
        INSERT INTO users (org_id, email, password_hash, role)
        VALUES (%s, %s, %s, 'admin')
        """,
        (
            org_id,
            current_app.config["BOOTSTRAP_ADMIN_EMAIL"].lower(),
            generate_password_hash(current_app.config["BOOTSTRAP_ADMIN_PASSWORD"]),
        ),
    )


def _ensure_indexes(cursor):
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_org_id ON users(org_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_frames_org_id ON frames(org_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sales_org_id ON sales(org_id)")

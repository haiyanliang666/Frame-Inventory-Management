from database import db_cursor, serialize_row, serialize_rows
from werkzeug.security import check_password_hash, generate_password_hash


def authenticate_user(email, password):
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT
                u.user_id,
                u.org_id,
                o.name AS org_name,
                u.email,
                u.password_hash,
                u.role
            FROM users u
            JOIN organizations o ON o.org_id = u.org_id
            WHERE u.email = %s
            """,
            (email.lower(),),
        )
        user = cursor.fetchone()

    if not user or not check_password_hash(user["password_hash"], password):
        return None

    user = serialize_row(user)
    user.pop("password_hash")
    return user


def list_users(org_id):
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT user_id, email, role, created_at
            FROM users
            WHERE org_id = %s
            ORDER BY created_at DESC
            """,
            (org_id,),
        )
        return serialize_rows(cursor.fetchall())


def create_user(org_id, email, password, role):
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO users (org_id, email, password_hash, role)
            VALUES (%s, %s, %s, %s)
            """,
            (org_id, email.lower(), generate_password_hash(password), role),
        )


def create_organization_with_admin(org_name, email, password):
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO organizations (name)
            VALUES (%s)
            RETURNING org_id
            """,
            (org_name,),
        )
        org_id = cursor.fetchone()["org_id"]
        cursor.execute(
            """
            INSERT INTO users (org_id, email, password_hash, role)
            VALUES (%s, %s, %s, 'admin')
            RETURNING user_id, org_id, email, role
            """,
            (org_id, email.lower(), generate_password_hash(password)),
        )
        user = serialize_row(cursor.fetchone())
        user["org_name"] = org_name
        return user


def frame_exists(org_id, frame_id):
    with db_cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM frames WHERE org_id = %s AND frame_id = %s",
            (org_id, frame_id),
        )
        return cursor.fetchone() is not None


def list_frames(org_id, search="", low_stock_only=False, low_stock_limit=2):
    params = [org_id]
    where = ["org_id = %s"]

    if search:
        like_search = f"%{search}%"
        where.append(
            "(frame_id ILIKE %s OR manufacturer ILIKE %s OR model ILIKE %s OR color ILIKE %s)"
        )
        params.extend([like_search, like_search, like_search, like_search])

    if low_stock_only:
        where.append("quantity <= %s")
        params.append(low_stock_limit)

    query = """
        SELECT frame_id, manufacturer, model, size, color, price, quantity
        FROM frames
    """
    if where:
        query += " WHERE " + " AND ".join(where)
    query += " ORDER BY frame_id"

    with db_cursor() as cursor:
        cursor.execute(query, params)
        return serialize_rows(cursor.fetchall())


def get_frame(org_id, frame_id):
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT frame_id, manufacturer, model, size, color, price, quantity
            FROM frames
            WHERE org_id = %s AND frame_id = %s
            """,
            (org_id, frame_id),
        )
        row = cursor.fetchone()
        return serialize_row(row) if row else None


def create_frame(org_id, data):
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO frames (frame_id, org_id, manufacturer, model, size, color, price, quantity)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                data["frame_id"],
                org_id,
                data["manufacturer"],
                data["model"],
                data["size"],
                data["color"],
                data["price"],
                data["quantity"],
            ),
        )


def update_frame(org_id, frame_id, data):
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            UPDATE frames
            SET manufacturer = %s,
                model = %s,
                size = %s,
                color = %s,
                price = %s,
                quantity = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE org_id = %s AND frame_id = %s
            """,
            (
                data["manufacturer"],
                data["model"],
                data["size"],
                data["color"],
                data["price"],
                data["quantity"],
                org_id,
                frame_id,
            ),
        )
        return cursor.rowcount


def delete_frame(org_id, frame_id):
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            "DELETE FROM frames WHERE org_id = %s AND frame_id = %s",
            (org_id, frame_id),
        )
        return cursor.rowcount


def record_sale(org_id, data):
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            """
            SELECT quantity
            FROM frames
            WHERE org_id = %s AND frame_id = %s
            FOR UPDATE
            """,
            (org_id, data["frame_id"]),
        )
        frame = cursor.fetchone()
        if not frame:
            raise ValueError("Frame ID does not exist.")

        if frame["quantity"] < data["quantity"]:
            raise ValueError("Insufficient stock to complete this sale.")

        cursor.execute(
            """
            INSERT INTO sales (org_id, frame_id, quantity, sale_price)
            VALUES (%s, %s, %s, %s)
            """,
            (org_id, data["frame_id"], data["quantity"], data["sale_price"]),
        )
        cursor.execute(
            """
            UPDATE frames
            SET quantity = quantity - %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE org_id = %s AND frame_id = %s
            """,
            (data["quantity"], org_id, data["frame_id"]),
        )


def list_sales(org_id):
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT
                s.sale_id,
                s.frame_id,
                f.manufacturer,
                f.model,
                f.price AS frame_price,
                s.quantity,
                s.sale_price,
                s.quantity * f.price AS frame_price_total,
                s.quantity * s.sale_price AS total,
                s.quantity * s.sale_price - s.quantity * f.price AS revenue_difference,
                s.sale_date
            FROM sales s
            JOIN frames f ON f.org_id = s.org_id AND f.frame_id = s.frame_id
            WHERE s.org_id = %s
            ORDER BY s.sale_date DESC
            """,
            (org_id,),
        )
        return serialize_rows(cursor.fetchall())


def list_frame_sales_summary(org_id):
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT
                f.frame_id,
                f.manufacturer,
                f.model,
                f.price AS frame_price,
                COALESCE(SUM(s.quantity), 0) AS units_sold,
                COALESCE(AVG(s.sale_price), 0) AS average_sale_price,
                COALESCE(SUM(s.quantity * s.sale_price), 0) AS sales_revenue,
                COALESCE(SUM(s.quantity * f.price), 0) AS frame_price_total,
                COALESCE(SUM(s.quantity * s.sale_price), 0)
                    - COALESCE(SUM(s.quantity * f.price), 0) AS revenue_difference
            FROM frames f
            LEFT JOIN sales s ON s.org_id = f.org_id AND s.frame_id = f.frame_id
            WHERE f.org_id = %s
            GROUP BY f.frame_id, f.manufacturer, f.model, f.price
            ORDER BY sales_revenue DESC, f.frame_id ASC
            """,
            (org_id,),
        )
        return serialize_rows(cursor.fetchall())


def list_manufacturer_sales_summary(org_id):
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT
                f.manufacturer,
                COUNT(DISTINCT f.frame_id) AS frame_types,
                COALESCE(SUM(s.quantity), 0) AS units_sold,
                COALESCE(AVG(s.sale_price), 0) AS average_sale_price,
                COALESCE(SUM(s.quantity * s.sale_price), 0) AS sales_revenue,
                COALESCE(SUM(s.quantity * f.price), 0) AS frame_price_total,
                COALESCE(SUM(s.quantity * s.sale_price), 0)
                    - COALESCE(SUM(s.quantity * f.price), 0) AS revenue_difference
            FROM frames f
            LEFT JOIN sales s ON s.org_id = f.org_id AND s.frame_id = f.frame_id
            WHERE f.org_id = %s
            GROUP BY f.manufacturer
            ORDER BY sales_revenue DESC, f.manufacturer ASC
            """,
            (org_id,),
        )
        return serialize_rows(cursor.fetchall())


def get_sales_performance(org_id):
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT
                sale_date::date AS period,
                SUM(quantity) AS units_sold,
                SUM(quantity * sale_price) AS revenue
            FROM sales
            WHERE org_id = %s
            GROUP BY sale_date::date
            ORDER BY period DESC
            """,
            (org_id,),
        )
        daily = serialize_rows(cursor.fetchall())

        cursor.execute(
            """
            SELECT
                date_trunc('week', sale_date)::date AS period,
                SUM(quantity) AS units_sold,
                SUM(quantity * sale_price) AS revenue
            FROM sales
            WHERE org_id = %s
            GROUP BY date_trunc('week', sale_date)::date
            ORDER BY period DESC
            """,
            (org_id,),
        )
        weekly = serialize_rows(cursor.fetchall())

        cursor.execute(
            """
            SELECT
                date_trunc('month', sale_date)::date AS period,
                SUM(quantity) AS units_sold,
                SUM(quantity * sale_price) AS revenue
            FROM sales
            WHERE org_id = %s
            GROUP BY date_trunc('month', sale_date)::date
            ORDER BY period DESC
            """,
            (org_id,),
        )
        monthly = serialize_rows(cursor.fetchall())

        cursor.execute(
            """
            SELECT
                sale_date::date AS period,
                SUM(quantity) AS units_sold,
                SUM(quantity * sale_price) AS revenue
            FROM sales
            WHERE org_id = %s
            GROUP BY sale_date::date
            ORDER BY revenue DESC, units_sold DESC, period ASC
            LIMIT 1
            """,
            (org_id,),
        )
        best_day = cursor.fetchone()

        cursor.execute(
            """
            SELECT
                sale_date::date AS period,
                SUM(quantity) AS units_sold,
                SUM(quantity * sale_price) AS revenue
            FROM sales
            WHERE org_id = %s
            GROUP BY sale_date::date
            ORDER BY revenue ASC, units_sold ASC, period ASC
            LIMIT 1
            """,
            (org_id,),
        )
        worst_day = cursor.fetchone()

    return {
        "daily": daily,
        "weekly": weekly,
        "monthly": monthly,
        "best_day": serialize_row(best_day) if best_day else None,
        "worst_day": serialize_row(worst_day) if worst_day else None,
    }


def get_dashboard_summary(org_id, low_stock_limit=2):
    with db_cursor() as cursor:
        cursor.execute(
            """
            SELECT
                COUNT(*) AS frame_types,
                COALESCE(SUM(quantity), 0) AS total_units,
                COALESCE(SUM(quantity * price), 0) AS inventory_value,
                COUNT(*) FILTER (WHERE quantity <= %s) AS low_stock_count
            FROM frames
            WHERE org_id = %s
            """,
            (low_stock_limit, org_id),
        )
        summary = serialize_row(cursor.fetchone())

        cursor.execute(
            """
            SELECT
                COALESCE(SUM(quantity), 0) AS units_sold,
                COALESCE(SUM(quantity * sale_price), 0) AS revenue
            FROM sales
            WHERE org_id = %s
            """
            ,
            (org_id,),
        )
        sales_summary = serialize_row(cursor.fetchone())

        cursor.execute(
            """
            SELECT frame_id, manufacturer, model, quantity
            FROM frames
            WHERE org_id = %s AND quantity <= %s
            ORDER BY quantity ASC, frame_id ASC
            LIMIT 5
            """,
            (org_id, low_stock_limit),
        )
        low_stock = serialize_rows(cursor.fetchall())

        cursor.execute(
            """
            SELECT s.frame_id, f.manufacturer, f.model, SUM(s.quantity) AS sold
            FROM sales s
            JOIN frames f ON f.org_id = s.org_id AND f.frame_id = s.frame_id
            WHERE s.org_id = %s
            GROUP BY s.frame_id, f.manufacturer, f.model
            ORDER BY sold DESC
            LIMIT 5
            """,
            (org_id,),
        )
        best_sellers = serialize_rows(cursor.fetchall())

    summary.update(sales_summary)
    summary["low_stock"] = low_stock
    summary["best_sellers"] = best_sellers
    return summary

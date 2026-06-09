from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, flash, g, make_response, redirect, render_template, request, url_for
from psycopg2 import IntegrityError

from auth import create_token, current_org_id, login_required, roles_required
import services


main_bp = Blueprint("main", __name__)


def _parse_frame_form(form):
    errors = []
    frame_id = form.get("frame_id", "").strip().upper()
    manufacturer = form.get("manufacturer", "").strip()
    model = form.get("model", "").strip()
    size = form.get("size", "").strip()
    color = form.get("color", "").strip()
    price_text = form.get("price", "").strip()
    quantity_text = form.get("quantity", "").strip()

    if len(frame_id) != 4:
        errors.append("Frame ID must be exactly 4 characters.")
    for field_name, value in (
        ("Manufacturer", manufacturer),
        ("Model", model),
        ("Size", size),
        ("Color", color),
    ):
        if not value:
            errors.append(f"{field_name} is required.")

    try:
        price = Decimal(price_text)
        if price < 0:
            errors.append("Price cannot be negative.")
    except InvalidOperation:
        price = Decimal("0")
        errors.append("Price must be a valid number.")

    try:
        quantity = int(quantity_text)
        if quantity < 0:
            errors.append("Quantity cannot be negative.")
    except ValueError:
        quantity = 0
        errors.append("Quantity must be a whole number.")

    return {
        "frame_id": frame_id,
        "manufacturer": manufacturer,
        "model": model,
        "size": size,
        "color": color,
        "price": price,
        "quantity": quantity,
    }, errors


def _parse_sale_form(form):
    errors = []
    frame_id = form.get("frame_id", "").strip().upper()
    quantity_text = form.get("quantity", "").strip()
    sale_price_text = form.get("sale_price", "").strip()

    if len(frame_id) != 4:
        errors.append("Frame ID must be exactly 4 characters.")

    try:
        quantity = int(quantity_text)
        if quantity <= 0:
            errors.append("Quantity sold must be greater than zero.")
    except ValueError:
        quantity = 0
        errors.append("Quantity sold must be a whole number.")

    try:
        sale_price = Decimal(sale_price_text)
        if sale_price < 0:
            errors.append("Sale price cannot be negative.")
    except InvalidOperation:
        sale_price = Decimal("0")
        errors.append("Sale price must be a valid number.")

    return {"frame_id": frame_id, "quantity": quantity, "sale_price": sale_price}, errors


def _parse_user_form(form):
    errors = []
    email = form.get("email", "").strip().lower()
    password = form.get("password", "")
    role = form.get("role", "").strip()

    if "@" not in email:
        errors.append("Email must be valid.")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters.")
    if role not in {"admin", "staff", "viewer"}:
        errors.append("Role must be admin, staff, or viewer.")

    return {"email": email, "password": password, "role": role}, errors


def _parse_org_registration_form(form):
    errors = []
    org_name = form.get("org_name", "").strip()
    email = form.get("email", "").strip().lower()
    password = form.get("password", "")

    if not org_name:
        errors.append("Organization name is required.")
    if "@" not in email:
        errors.append("Admin email must be valid.")
    if len(password) < 6:
        errors.append("Password must be at least 6 characters.")

    return {"org_name": org_name, "email": email, "password": password}, errors


@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("current_user"):
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        user = services.authenticate_user(email, password)
        if user:
            response = make_response(redirect(url_for("main.dashboard")))
            response.set_cookie(
                current_app.config["JWT_COOKIE_NAME"],
                create_token(user),
                httponly=True,
                samesite="Lax",
            )
            return response

        flash("Invalid email or password.", "error")

    return render_template("login.html")


@main_bp.route("/register-organization", methods=["GET", "POST"])
def register_organization():
    if g.get("current_user"):
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        org_data, errors = _parse_org_registration_form(request.form)
        if not errors:
            try:
                user = services.create_organization_with_admin(
                    org_data["org_name"],
                    org_data["email"],
                    org_data["password"],
                )
                response = make_response(redirect(url_for("main.dashboard")))
                response.set_cookie(
                    current_app.config["JWT_COOKIE_NAME"],
                    create_token(user),
                    httponly=True,
                    samesite="Lax",
                )
                flash("Organization created. You are logged in as admin.", "success")
                return response
            except IntegrityError:
                errors.append("A user with that email already exists.")

        for error in errors:
            flash(error, "error")

    return render_template("register_organization.html")


@main_bp.route("/logout", methods=["POST"])
def logout():
    response = make_response(redirect(url_for("main.login")))
    response.delete_cookie(current_app.config["JWT_COOKIE_NAME"])
    return response


@main_bp.route("/")
@login_required
def dashboard():
    summary = services.get_dashboard_summary(
        current_org_id(),
        current_app.config["LOW_STOCK_LIMIT"],
    )
    return render_template("dashboard.html", summary=summary)


@main_bp.route("/inventory")
@login_required
def inventory():
    search = request.args.get("search", "").strip()
    low_stock_only = request.args.get("low_stock") == "1"
    frames = services.list_frames(
        current_org_id(),
        search=search,
        low_stock_only=low_stock_only,
        low_stock_limit=current_app.config["LOW_STOCK_LIMIT"],
    )
    return render_template(
        "inventory.html",
        frames=frames,
        search=search,
        low_stock_only=low_stock_only,
        low_stock_limit=current_app.config["LOW_STOCK_LIMIT"],
    )


@main_bp.route("/inventory/new", methods=["GET", "POST"])
@roles_required("admin", "staff")
def create_frame():
    frame = {
        "frame_id": "",
        "manufacturer": "",
        "model": "",
        "size": "",
        "color": "",
        "price": "",
        "quantity": "",
    }
    if request.method == "POST":
        frame, errors = _parse_frame_form(request.form)
        if not errors:
            try:
                services.create_frame(current_org_id(), frame)
                flash("Frame added successfully.", "success")
                return redirect(url_for("main.inventory"))
            except IntegrityError:
                errors.append("Frame ID already exists.")

        for error in errors:
            flash(error, "error")

    return render_template("frame_form.html", frame=frame, mode="new")


@main_bp.route("/inventory/<frame_id>/edit", methods=["GET", "POST"])
@roles_required("admin", "staff")
def edit_frame(frame_id):
    frame = services.get_frame(current_org_id(), frame_id)
    if not frame:
        flash("Frame was not found.", "error")
        return redirect(url_for("main.inventory"))

    if request.method == "POST":
        form_frame, errors = _parse_frame_form(request.form)
        form_frame["frame_id"] = frame_id
        if not errors:
            services.update_frame(current_org_id(), frame_id, form_frame)
            flash("Frame updated successfully.", "success")
            return redirect(url_for("main.inventory"))

        frame = form_frame
        for error in errors:
            flash(error, "error")

    return render_template("frame_form.html", frame=frame, mode="edit")


@main_bp.route("/inventory/<frame_id>/delete", methods=["POST"])
@roles_required("admin")
def delete_frame(frame_id):
    try:
        deleted = services.delete_frame(current_org_id(), frame_id)
        if deleted:
            flash("Frame deleted successfully.", "success")
        else:
            flash("Frame was not found.", "error")
    except IntegrityError:
        flash("This frame has sales records, so it cannot be deleted.", "error")
    return redirect(url_for("main.inventory"))


@main_bp.route("/sales", methods=["GET", "POST"])
@login_required
def sales():
    if request.method == "POST":
        if g.current_user["role"] not in {"admin", "staff"}:
            flash("You do not have permission to record sales.", "error")
            return redirect(url_for("main.sales"))

        sale, errors = _parse_sale_form(request.form)
        if not errors:
            try:
                services.record_sale(current_org_id(), sale)
                flash("Sale recorded and inventory updated.", "success")
                return redirect(url_for("main.sales"))
            except ValueError as exc:
                errors.append(str(exc))

        for error in errors:
            flash(error, "error")

    frame_options = services.list_frames(current_org_id())
    sales_rows = services.list_sales(current_org_id())
    return render_template("sales.html", frames=frame_options, sales=sales_rows)


@main_bp.route("/reports")
@login_required
def reports():
    summary = services.get_dashboard_summary(
        current_org_id(),
        current_app.config["LOW_STOCK_LIMIT"],
    )
    sales_rows = services.list_sales(current_org_id())
    manufacturer_sales_summary = services.list_manufacturer_sales_summary(current_org_id())
    sales_performance = services.get_sales_performance(current_org_id())
    return render_template(
        "reports.html",
        summary=summary,
        sales=sales_rows,
        manufacturer_sales_summary=manufacturer_sales_summary,
        sales_performance=sales_performance,
    )


@main_bp.route("/users", methods=["GET", "POST"])
@roles_required("admin")
def users():
    if request.method == "POST":
        user_data, errors = _parse_user_form(request.form)
        if not errors:
            try:
                services.create_user(
                    current_org_id(),
                    user_data["email"],
                    user_data["password"],
                    user_data["role"],
                )
                flash("User created successfully.", "success")
                return redirect(url_for("main.users"))
            except IntegrityError:
                errors.append("A user with that email already exists.")

        for error in errors:
            flash(error, "error")

    users_list = services.list_users(current_org_id())
    return render_template("users.html", users=users_list)

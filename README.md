# Frame Inventory Web App

A Flask and PostgreSQL web application for managing eyeglass frame inventory, sales activity, and business reporting across multiple organizations.

The app is built for optical shops or small teams that need a simple way to track frame stock, record sales, monitor low inventory, and separate data by organization.

## Features

- Secure login with JWT-based authentication
- Organization registration with an admin account
- Multi-tenant data isolation by organization
- Role-based access for admin, staff, and viewer users
- Inventory dashboard with stock, value, revenue, and low-stock metrics
- Searchable frame inventory by frame ID, manufacturer, model, or color
- Add, edit, and delete frame records
- Sale recording with automatic inventory deduction
- Transaction-safe sales updates using PostgreSQL row locking
- Sales history with revenue and price difference calculations
- Reports by manufacturer, day, week, month, and top sellers
- Admin user management
- Environment-based configuration

## Tech Stack

- Python
- Flask
- PostgreSQL
- psycopg2
- PyJWT
- Werkzeug password hashing
- HTML, CSS, and JavaScript

## Project Structure

```text
frame_inventory_webapp/
|-- app.py
|-- auth.py
|-- config.py
|-- database.py
|-- routes.py
|-- services.py
|-- schema.sql
|-- requirements.txt
|-- static/
|   |-- css/
|   `-- js/
`-- templates/
```

## Getting Started

### Prerequisites

- Python 3.10 or newer
- PostgreSQL
- A PostgreSQL database for the app

### Installation

1. Clone the repository.

```bash
git clone https://github.com/your-username/frame_inventory_webapp.git
cd frame_inventory_webapp
```

2. Create and activate a virtual environment.

```bash
python3 -m venv .venv
source .venv/bin/activate
```

3. Install dependencies.

```bash
pip install -r requirements.txt
```

4. Create a `.env` file in the project root.

```env
FLASK_SECRET_KEY=replace-with-a-secure-secret
DATABASE_URL=postgresql://postgres:password@localhost:5432/frame_inventory
DB_CONNECT_TIMEOUT=5
DB_CONNECT_RETRIES=2
LOW_STOCK_LIMIT=5
JWT_EXPIRES_HOURS=8
BOOTSTRAP_ORG_NAME=Default Organization
BOOTSTRAP_ADMIN_EMAIL=admin@example.com
BOOTSTRAP_ADMIN_PASSWORD=admin123
```

5. Run the app.

```bash
flask --app app run --debug
```

6. Open the app in your browser.

```text
http://127.0.0.1:5000
```

## Database

The app initializes its database tables from `schema.sql` when it starts. It creates tables for:

- organizations
- users
- frames
- sales

If the users table is empty, the app creates a bootstrap admin user from the `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` environment variables.

Sales are recorded inside a database transaction. The selected frame row is locked while the sale is being processed, so the inventory count and sales record stay consistent.

## User Roles

| Role | Permissions |
| --- | --- |
| Admin | Manage users, manage inventory, record sales, view dashboard and reports |
| Staff | Add and edit inventory, record sales, view dashboard and reports |
| Viewer | View dashboard, inventory, sales, and reports |

## Main Pages

| Page | Route | Description |
| --- | --- | --- |
| Login | `/login` | Sign in to an existing account |
| Register Organization | `/register-organization` | Create a new organization and admin user |
| Dashboard | `/` | View inventory, sales, revenue, and low-stock summaries |
| Inventory | `/inventory` | Search, filter, add, edit, or delete frames |
| Sales | `/sales` | Record sales and review sales history |
| Reports | `/reports` | Review manufacturer, daily, weekly, and monthly sales performance |
| Users | `/users` | Admin-only user management |

## Environment Variables

| Variable | Description | Default |
| --- | --- | --- |
| `FLASK_SECRET_KEY` | Secret key used to sign JWTs | `dev-secret-key` |
| `DATABASE_URL` | PostgreSQL connection string | Configured in `config.py` |
| `DB_CONNECT_TIMEOUT` | Database connection timeout in seconds | `5` |
| `DB_CONNECT_RETRIES` | Number of database connection retries | `2` |
| `LOW_STOCK_LIMIT` | Quantity threshold for low-stock alerts | `5` |
| `JWT_EXPIRES_HOURS` | Login token lifetime in hours | `8` |
| `BOOTSTRAP_ORG_NAME` | Initial organization name | `Default Organization` |
| `BOOTSTRAP_ADMIN_EMAIL` | Initial admin email | `admin@example.com` |
| `BOOTSTRAP_ADMIN_PASSWORD` | Initial admin password | `admin123` |

## Development Notes

- Frame IDs must be exactly four characters.
- Frame prices and sale prices cannot be negative.
- Sale quantity must be greater than zero.
- Frames with sales records cannot be deleted because sales reference frame IDs.
- Auth tokens are stored in an HTTP-only cookie named `frame_inventory_token`.
- Inventory, sales, reports, and users are filtered by the logged-in user's organization.

## Future Improvements

- Add automated tests
- Add CSV import and export
- Add password reset flow
- Add deployment instructions
- Add screenshots or demo GIFs

## License

No license has been added yet.

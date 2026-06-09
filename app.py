import psycopg2
from flask import Flask, render_template

from auth import load_current_user
from config import Config
from database import init_db
from routes import main_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.before_request(load_current_user)
    app.register_blueprint(main_bp)

    @app.context_processor
    def inject_current_user():
        from flask import g

        return {"current_user": g.get("current_user")}

    @app.errorhandler(psycopg2.OperationalError)
    def handle_database_error(error):
        return render_template("database_error.html", error=error), 503

    with app.app_context():
        try:
            init_db()
        except psycopg2.OperationalError as error:
            app.logger.warning("Database initialization failed: %s", error)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)

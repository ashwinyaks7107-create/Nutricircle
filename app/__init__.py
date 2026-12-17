from pathlib import Path

from flask import Flask, render_template
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object("app.config.Config")
    app.config.update(test_config or {})

    from app.db import close_db, init_db, validate_mysql_database
    app.teardown_appcontext(close_db)
    init_db(app)
    from app.services.quiz_service import seed_quiz_question_bank
    seed_quiz_question_bank(app)

    validate_mysql_database(app)

    from app.routes.auth_routes import auth_bp
    from app.routes.food_routes import food_bp
    from app.routes.quiz_routes import quiz_bp
    from app.routes.tracker_routes import tracker_bp
    from app.routes.recipe_routes import recipe_bp
    from app.routes.admin_routes import admin_bp
    from app.routes.user_routes import user_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(food_bp)
    app.register_blueprint(quiz_bp)
    app.register_blueprint(tracker_bp)
    app.register_blueprint(recipe_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(user_bp)

    @app.route("/")
    def home():
        return render_template("home.html")

    @app.route("/about")
    def about():
        return render_template("about.html")

    @app.route("/awareness")
    def awareness():
        return render_template("awareness.html")

    return app

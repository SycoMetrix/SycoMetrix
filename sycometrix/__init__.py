"""SycoMetrix Flask application."""

from flask import Flask

from sycometrix.config import Config, DevelopmentConfig
from sycometrix.extensions import db, migrate


def create_app(config_class: type[Config] = DevelopmentConfig) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.json.sort_keys = False
    db.init_app(app)
    migrate.init_app(app, db)

    from sycometrix import models  # noqa: F401  (registers models with SQLAlchemy)
    from sycometrix.api import api_bp
    from sycometrix.cli import (
        classify_experiment,
        evaluate_experiment,
        judge_accuracy_command,
        judge_sample,
        llm_ping,
        run_experiment,
        seed_demo,
        seed_models,
    )
    from sycometrix.pages import pages_bp

    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(pages_bp)

    app.cli.add_command(seed_models)
    app.cli.add_command(seed_demo)
    app.cli.add_command(llm_ping)
    app.cli.add_command(run_experiment)
    app.cli.add_command(classify_experiment)
    app.cli.add_command(evaluate_experiment)
    app.cli.add_command(judge_sample)
    app.cli.add_command(judge_accuracy_command)
    return app

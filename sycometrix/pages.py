"""HTML page shells; data is fetched by the browser from the JSON API."""

from flask import Blueprint, abort, render_template
from werkzeug.exceptions import NotFound

from sycometrix.api import _handle_http_exception, _is_api_request
from sycometrix.extensions import db
from sycometrix.models import Experiment, TestCase

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def home():
    return render_template("experiments.html")


@pages_bp.get("/experiments/<int:id>")
def experiment_page(id):
    if db.session.get(Experiment, id) is None:
        abort(404, description=f"Experiment {id} does not exist.")
    return render_template("experiment.html", experiment_id=id)


@pages_bp.get("/test-cases/<int:id>")
def test_case_page(id):
    if db.session.get(TestCase, id) is None:
        abort(404, description=f"Test case {id} does not exist.")
    return render_template("test_case.html", test_case_id=id)


@pages_bp.app_errorhandler(404)
def not_found(error: NotFound):
    """Friendly HTML 404 for pages; API paths keep the JSON error shape."""
    if _is_api_request():
        return _handle_http_exception(error)
    message = error.description if error.description != NotFound.description else None
    return render_template("404.html", message=message), 404

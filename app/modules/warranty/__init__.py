from flask import Blueprint
bp = Blueprint("warranty", __name__)
from . import routes  # noqa
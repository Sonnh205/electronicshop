from flask import Blueprint
bp = Blueprint("promotion", __name__)
from . import routes  # noqa
from flask import redirect, request, url_for
from . import bp


@bp.route("/")
def search_view():
    return redirect(url_for("catalog.list_products_view", **request.args.to_dict()))
from flask import jsonify
from . import bp
from .service import RecommendationService

svc = RecommendationService()


@bp.route("/similar/<int:product_id>")
def similar(product_id):
    return jsonify(svc.similar_products(product_id))


@bp.route("/bought-together/<int:product_id>")
def bought_together(product_id):
    return jsonify(svc.frequently_bought_together(product_id))
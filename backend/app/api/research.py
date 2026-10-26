"""Research metadata endpoints for Phase 10."""
from __future__ import annotations

from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from . import api_bp
from ..services import research_service


def _error(message: str, code: str, status: int):
    return jsonify({"error": message, "code": code}), status


def _int_arg(name: str, default: int, maximum: int | None = None) -> int:
    value = request.args.get(name, default, type=int)
    value = max(value, 1)
    return min(value, maximum) if maximum else value


@api_bp.route('/research/overview', methods=['GET'])
@jwt_required()
def research_overview():
    """Return the research landing payload for future frontend pages."""
    try:
        return jsonify(research_service.overview(user_id=get_jwt_identity())), 200
    except Exception:
        return _error("Failed to load research overview", "research_overview_failed", 500)


@api_bp.route('/research/datasets', methods=['GET'])
@jwt_required()
def research_datasets():
    """Return dataset governance metadata from the manifest."""
    try:
        filters = {
            "task": request.args.get("task"),
            "priority": request.args.get("priority"),
            "status": request.args.get("status"),
        }
        return jsonify({"datasets": research_service.list_datasets(filters)}), 200
    except Exception:
        return _error("Failed to load research datasets", "research_datasets_failed", 500)


@api_bp.route('/research/experiments', methods=['GET'])
@jwt_required()
def research_experiments():
    """List indexed research experiment runs."""
    try:
        filters = {
            "dataset_id": request.args.get("dataset_id"),
            "task": request.args.get("task"),
            "model": request.args.get("model"),
            "stage": request.args.get("stage"),
            "status": request.args.get("status"),
        }
        payload = research_service.list_experiments(
            filters=filters,
            page=_int_arg("page", 1),
            per_page=_int_arg("per_page", 20, maximum=100),
            user_id=get_jwt_identity(),
        )
        return jsonify(payload), 200
    except Exception:
        return _error("Failed to load research experiments", "research_experiments_failed", 500)


@api_bp.route('/research/experiments/<experiment_id>', methods=['GET'])
@jwt_required()
def research_experiment_detail(experiment_id):
    """Return one indexed research run by UUID or run_id."""
    try:
        payload = research_service.get_experiment(experiment_id, user_id=get_jwt_identity())
        if not payload:
            return _error("Research experiment not found", "research_experiment_not_found", 404)
        return jsonify(payload), 200
    except Exception:
        return _error("Failed to load research experiment", "research_experiment_failed", 500)


@api_bp.route('/research/results', methods=['GET'])
@jwt_required()
def research_results():
    """Return flattened model metrics for comparison views."""
    try:
        filters = {
            "dataset_id": request.args.get("dataset_id"),
            "task": request.args.get("task"),
            "model": request.args.get("model"),
            "stage": request.args.get("stage"),
        }
        return jsonify(research_service.results(filters, user_id=get_jwt_identity())), 200
    except Exception:
        return _error("Failed to load research results", "research_results_failed", 500)


@api_bp.route('/research/explainability', methods=['GET'])
@jwt_required()
def research_explained_samples():
    """Return the samples that have an explanation."""
    try:
        return jsonify(research_service.explained_samples(user_id=get_jwt_identity())), 200
    except Exception:
        return _error("Failed to load research explanations", "research_explanations_failed", 500)


@api_bp.route('/research/explainability/<sample_id>', methods=['GET'])
@jwt_required()
def research_explainability(sample_id):
    """Return one indexed sample explanation."""
    try:
        filters = {
            "experiment_id": request.args.get("experiment_id"),
            "run_id": request.args.get("run_id"),
            "model": request.args.get("model"),
        }
        payload = research_service.explainability(sample_id, filters, user_id=get_jwt_identity())
        if not payload:
            return _error("Research explanation not found", "research_explanation_not_found", 404)
        return jsonify(payload), 200
    except Exception:
        return _error("Failed to load research explanation", "research_explanation_failed", 500)


@api_bp.route('/research/error-analysis', methods=['GET'])
@jwt_required()
def research_error_analysis():
    """Return indexed error-analysis samples and summary counts."""
    try:
        filters = {
            "experiment_id": request.args.get("experiment_id"),
            "run_id": request.args.get("run_id"),
            "model": request.args.get("model"),
            "error_type": request.args.get("error_type"),
        }
        return jsonify(research_service.error_analysis(
            filters, _int_arg("limit", 25, maximum=100), user_id=get_jwt_identity()
        )), 200
    except Exception:
        return _error("Failed to load research error analysis", "research_error_analysis_failed", 500)

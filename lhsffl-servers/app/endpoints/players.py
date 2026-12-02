from flask import Blueprint, jsonify, request

from app.logic.player_profile import get_value_history, get_player_profile, ATTRIBUTION
# Imported so the model is registered at app startup (db.create_all in tests); the
# sync code that uses it is only imported lazily.
from app.models.ktc_players import KtcPlayers  # noqa: F401
from app.models.player_contracts import PlayerContracts, PlayerContractYears  # noqa: F401

players = Blueprint('players', __name__)


@players.route('/players/<int:sleeper_id>/value-history', methods=['GET', 'OPTIONS'])
def player_value_history(sleeper_id):
    """Player header, daily trade values and league trades for the player profile page.
    Query param: source = ktc (default) | fantasycalc"""
    source = request.args.get('source', 'ktc')
    if source not in ATTRIBUTION:
        return jsonify(success=False, error=f'Invalid source. Use: {", ".join(ATTRIBUTION)}'), 400

    data = get_value_history(sleeper_id, source)
    if data is None:
        return jsonify(success=False, error='Player not found'), 404
    return jsonify(success=True, **data)


@players.route('/players/<int:sleeper_id>/profile', methods=['GET', 'OPTIONS'])
def player_profile(sleeper_id):
    """Full player profile: header, season and career stats, game logs, league history,
    teams played for, championships, honors and a KTC summary."""
    data = get_player_profile(sleeper_id)
    if data is None:
        return jsonify(success=False, error='Player not found'), 404
    return jsonify(success=True, **data)

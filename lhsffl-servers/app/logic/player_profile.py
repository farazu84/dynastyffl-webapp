"""Data for the player profile page: header info, value history and league trades."""
from collections import defaultdict
from datetime import date

from app import db
from app.models.players import Players
from app.models.player_value_history import PlayerValueHistory
from app.models.teams import Teams
from app.models.transactions import Transactions
from app.models.transaction_players import TransactionPlayers
from app.logic.player_values.ktc_parse import parse_date

ATTRIBUTION = {
    'ktc': {'name': 'KeepTradeCut', 'url': 'https://keeptradecut.com'},
    'fantasycalc': {'name': 'FantasyCalc', 'url': 'https://fantasycalc.com'},
}


def _decimal_age(birth_date, today=None):
    born = parse_date(birth_date)
    if not born:
        return None
    today = today or date.today()
    return round((today - born).days / 365.25, 1)


def player_header(player):
    return {
        'sleeper_id': player.sleeper_id,
        'first_name': player.first_name,
        'last_name': player.last_name,
        'position': player.position,
        'nfl_team': player.nfl_team,
        'age': _decimal_age(player.birth_date) or player.age,
        'height': player.height,
        'weight': player.weight,
        'years_exp': player.years_exp,
        'college': player.college,
        'number': player.player_number,
        'injury': ({
            'status': player.injury_status,
            'body_part': player.injury_body_part,
            'practice': player.practice_participation,
        } if player.injury_status else None),
        'league_team': player.team.team_name if player.team else None,
        'league_team_id': player.team_id,
    }


def value_points(sleeper_id, source):
    rows = (PlayerValueHistory.query
            .filter_by(sleeper_id=sleeper_id, source=source)
            .order_by(PlayerValueHistory.date)
            .all())
    return [{
        'd': r.date.isoformat(),
        'v': r.value,
        'pr': r.positional_rank,
        'or': r.overall_rank,
    } for r in rows]


def league_trades(sleeper_id):
    """Completed league trades that moved this player, oldest first."""
    moves = (db.session.query(Transactions, TransactionPlayers)
             .join(TransactionPlayers, TransactionPlayers.transaction_id == Transactions.transaction_id)
             .filter(TransactionPlayers.player_sleeper_id == sleeper_id,
                     Transactions.type == 'trade',
                     Transactions.status == 'complete')
             .all())

    by_txn = defaultdict(lambda: {'from': None, 'to': None, 'txn': None})
    for txn, move in moves:
        entry = by_txn[txn.transaction_id]
        entry['txn'] = txn
        entry['to' if move.action == 'add' else 'from'] = move.sleeper_roster_id

    roster_ids = {rid for e in by_txn.values() for rid in (e['from'], e['to']) if rid is not None}
    names = {t.sleeper_roster_id: t.team_name
             for t in Teams.query.filter(Teams.sleeper_roster_id.in_(roster_ids)).all()} if roster_ids else {}

    def team_name(rid):
        return None if rid is None else names.get(rid, f'Roster {rid}')

    trades = []
    for txn_id, e in by_txn.items():
        when = e['txn'].created_at or e['txn'].status_updated_at
        if when is None:
            continue
        trades.append({
            'transaction_id': txn_id,
            'date': when.date().isoformat(),
            'from_team': team_name(e['from']),
            'to_team': team_name(e['to']),
        })
    trades.sort(key=lambda t: t['date'])
    return trades


def get_value_history(sleeper_id, source='ktc'):
    """Return the profile payload, or None if the player doesn't exist."""
    player = Players.query.filter_by(sleeper_id=sleeper_id).first()
    if player is None:
        return None

    points = value_points(sleeper_id, source)
    current = None
    if points:
        last = points[-1]
        current = {'value': last['v'], 'positional_rank': last['pr'],
                   'overall_rank': last['or'], 'as_of': last['d']}

    return {
        'player': player_header(player),
        'source': source,
        'current': current,
        'points': points,
        'trades': league_trades(sleeper_id),
        'attribution': ATTRIBUTION[source],
    }


# ── Full profile (header, overview, stats, history) ─────────────────────────

# Superlative key -> (title, description of what earns it). Titles match the Superlatives
# archive page (src/views/archive/SuperlativesArchive.js).
HONOR_LABELS = {
    'most_traded': ('Most Wanted', lambda p: f"{p['trade_count']} trades"),
    'most_teams': ('Making The Rounds', lambda p: f"Rostered by {p['team_count']} teams"),
    'most_dropped': ('Ghosted', lambda p: f"Dropped {p['drop_count']} times"),
    'boomerang': ('Should I Call My Ex?', lambda p: f"Added by {p['team_name']} {p['times_added']} times"),
    'startup_loyalists': ("'Til Death Do Us Part", lambda p: f"Still with {p['team_name']} since the startup draft"),
    'startup_steals': ('Out Of Their League', lambda p: f"Startup pick {p['pick_no']}, still rostered"),
    'rookie_draft_steals': ('Robbing The Cradle', lambda p: f"{p['season']} round {p['round']} pick still with {p['team_name']}"),
    'the_franchise': ('The Franchise', lambda p: f"{p['total_points']} career points"),
    'workhorse': ('Workhorse', lambda p: f"{p['total_points']} points as a starter"),
    'tenured': ('Tenured', lambda p: f"{p['starts']} career starts"),
    'the_anchor': ('The Anchor', lambda p: f"{p['starts']} starts at {p['avg_points']} ppg"),
    'bench_warmers_revenge': ("Bench Warmer's Revenge", lambda p: f"{p['bench_points']} points on the bench"),
}


def _superlative_honors(sleeper_id, position):
    """Superlatives the player appears in: the league-wide top 5, or the top 5 at his position."""
    from app.logic.superlatives import (
        get_player_superlatives, get_draft_superlatives,
        get_scoring_superlatives, get_starter_superlatives,
    )
    merged = {}
    for getter in (get_player_superlatives, get_draft_superlatives,
                   get_scoring_superlatives, get_starter_superlatives):
        try:
            merged.update(getter())
        except Exception:
            continue

    honors = []
    for key, (title, describe) in HONOR_LABELS.items():
        overall = merged.get(key) or []
        at_pos = (merged.get(f'{key}_by_position') or {}).get(position) or []
        hit, rank_text = None, None
        for i, p in enumerate(overall):
            if p.get('player_sleeper_id') == sleeper_id:
                hit, rank_text = p, f'#{i + 1} overall'
                break
        if hit is None:
            for i, p in enumerate(at_pos):
                if p.get('player_sleeper_id') == sleeper_id:
                    hit, rank_text = p, f'#{i + 1} {position}'
                    break
        if hit is not None:
            try:
                detail = describe(hit)
            except KeyError:
                detail = None
            honors.append({'key': key, 'label': title, 'rank': rank_text, 'detail': detail})
    return honors


def ktc_summary(sleeper_id):
    """Latest KTC value and ranks, with 30-day and ~6-month changes."""
    from datetime import timedelta
    latest = (PlayerValueHistory.query
              .filter_by(source='ktc', sleeper_id=sleeper_id)
              .order_by(PlayerValueHistory.date.desc())
              .first())
    if latest is None:
        return None

    def on_or_before(days):
        return (PlayerValueHistory.query
                .filter(PlayerValueHistory.source == 'ktc',
                        PlayerValueHistory.sleeper_id == sleeper_id,
                        PlayerValueHistory.date <= latest.date - timedelta(days=days))
                .order_by(PlayerValueHistory.date.desc())
                .first())

    def change(days):
        then = on_or_before(days)
        if then is None:
            return None
        diff = latest.value - then.value
        return {'value': diff, 'percent': round(diff / then.value * 100) if then.value else None,
                'since': then.date.isoformat()}

    return {
        'value': latest.value,
        'overall_rank': latest.overall_rank,
        'positional_rank': latest.positional_rank,
        'as_of': latest.date.isoformat(),
        'change_30d': change(30),
        'change_6m': change(182),
    }


def _team_lookup():
    teams = {t.sleeper_roster_id: t for t in Teams.query.all()}

    def info(roster_id):
        team = teams.get(roster_id)
        if team is None:
            return {'team_id': None, 'name': f'Roster {roster_id}', 'roster_id': roster_id}
        return {'team_id': team.team_id, 'name': team.team_name, 'roster_id': roster_id}
    return info


def get_player_profile(sleeper_id):
    """Everything the profile modal shows except the KTC chart points. None if unknown."""
    from app.logic.history import title_weeks_by_year
    from app.logic import player_stats
    from app.logic.player_history import build_history, draft_entries, latest_move, attach_stint_dates

    player = Players.query.filter_by(sleeper_id=sleeper_id).first()
    if player is None:
        return None

    team_info = _team_lookup()
    played = player_stats.played_weeks_by_year()
    rows = player_stats.weekly_rows(sleeper_id, played)
    career, game_logs = player_stats.career(rows, player.position, played, lambda rid: team_info(rid)['name'])

    latest_played = max(((y, w[-1]) for y, w in played.items() if w), default=None)
    current_roster = player.team.sleeper_roster_id if player.team else None
    teams = player_stats.team_stints(rows, team_info, latest_played, current_roster)
    history = build_history(sleeper_id, team_info)
    attach_stint_dates(teams, history)
    drafts = draft_entries(sleeper_id, team_info)
    titles = player_stats.championships(sleeper_id, title_weeks_by_year(), team_info)

    honors = [{'key': 'champion', 'label': f"{t['year']} Champion", 'rank': None,
               'detail': f"On the {t['team']['name']} roster that won the {t['year']} championship"}
              for t in titles]
    honors += _superlative_honors(sleeper_id, player.position)

    return {
        'player': player_header(player),
        'draft': drafts[0] if drafts else None,
        'titles': titles,
        'honors': honors,
        'ktc': ktc_summary(sleeper_id),
        'season': career['seasons'][0] if career['seasons'] else None,
        'recent': player_stats.recent_form(rows),
        'latest_move': latest_move(history, player.team_id),
        'career': career,
        'game_logs': game_logs,
        'history': history,
        'teams': teams,
    }

"""League production for the player profile: weekly rows, career table, game logs,
position ranks, per-team stints and championships.

All numbers come from PlayerWeeklyStats, which only has rows for weeks a player was on
a league roster. Unplayed league weeks (Sleeper pre-populates future weeks with zero
rows) are excluded using the league's completed matchups.

A "game" is a week he actually played in the NFL (the `played` flag from Sleeper's
weekly stats): byes, injuries and inactive weeks don't count toward games, PPG, starts or
points per start, though they still count as weeks on a roster. Rows synced before the
flag existed have played = NULL; for those, scoring any points counts as playing.
"""
import time
from collections import OrderedDict, defaultdict

from sqlalchemy import and_, case, func

from app import db
from app.models.players import Players
from app.models.player_weekly_stats import PlayerWeeklyStats
from app.logic.superlatives import _played_year_weeks

# A player needs this many rostered games in a season to be ranked by PPG.
PPG_RANK_MIN_GAMES = 4
_RANK_CACHE_SECONDS = 3600
_rank_cache = {}


def played_weeks_by_year():
    """{year: sorted [week]} for every week the league has completed."""
    weeks = defaultdict(set)
    for year, week in _played_year_weeks():
        weeks[year].add(week)
    return {y: sorted(w) for y, w in weeks.items()}


def weekly_rows(sleeper_id, played):
    """The player's rostered weeks that were actually played, oldest first."""
    rows = (PlayerWeeklyStats.query
            .filter_by(player_sleeper_id=sleeper_id)
            .order_by(PlayerWeeklyStats.year, PlayerWeeklyStats.week)
            .all())
    return [r for r in rows if r.week in set(played.get(r.year, ()))]


def did_play(row):
    """Played an NFL game that week. Falls back to "scored points" until the flag is synced."""
    if row.played is not None:
        return bool(row.played)
    return float(row.points or 0) != 0


def _summarize(rows):
    games_rows = [r for r in rows if did_play(r)]
    starts_rows = [r for r in games_rows if r.is_starter]
    games = len(games_rows)
    starts = len(starts_rows)
    points = sum(float(r.points or 0) for r in rows)
    start_points = sum(float(r.points or 0) for r in starts_rows)
    return {
        'weeks_on_roster': len(rows),
        'games': games,
        'starts': starts,
        'points': round(points, 1),
        'ppg': round(points / games, 1) if games else None,
        'start_points': round(start_points, 1),
        'points_per_start': round(start_points / starts, 1) if starts else None,
    }


def season_position_ranks(year, position, played_weeks):
    """{sleeper_id: {'points_rank', 'ppg_rank'}} among league-rostered players at one
    position in one season. Cached per (year, position) for an hour."""
    key = (year, position)
    cached = _rank_cache.get(key)
    if cached and time.time() - cached[0] < _RANK_CACHE_SECONDS:
        return cached[1]

    played_game = case(
        (PlayerWeeklyStats.played.is_(True), 1),
        (and_(PlayerWeeklyStats.played.is_(None), PlayerWeeklyStats.points != 0), 1),
        else_=0)
    totals = (db.session.query(
                PlayerWeeklyStats.player_sleeper_id,
                func.sum(PlayerWeeklyStats.points).label('points'),
                func.sum(played_game).label('games'))
              .join(Players, Players.sleeper_id == PlayerWeeklyStats.player_sleeper_id)
              .filter(PlayerWeeklyStats.year == year,
                      PlayerWeeklyStats.week.in_(played_weeks or [-1]),
                      Players.position == position)
              .group_by(PlayerWeeklyStats.player_sleeper_id)
              .all())

    # MySQL returns SUM() as Decimal (and points as float), so normalize before dividing.
    totals = [(r.player_sleeper_id, float(r.points or 0), int(r.games or 0)) for r in totals]
    by_points = sorted(totals, key=lambda t: -t[1])
    eligible = [t for t in totals if t[2] >= PPG_RANK_MIN_GAMES]
    by_ppg = sorted(eligible, key=lambda t: -(t[1] / t[2]))

    ranks = defaultdict(dict)
    for i, (sid, _, _) in enumerate(by_points):
        ranks[sid]['points_rank'] = i + 1
    for i, (sid, _, _) in enumerate(by_ppg):
        ranks[sid]['ppg_rank'] = i + 1
    ranks = dict(ranks)
    _rank_cache[key] = (time.time(), ranks)
    return ranks


def career(rows, position, played, team_name):
    """Per-season rows (newest first) plus a career total, and per-season game logs."""
    by_year = OrderedDict()
    for r in rows:
        by_year.setdefault(r.year, []).append(r)

    seasons, logs = [], {}
    for year, year_rows in by_year.items():
        summary = _summarize(year_rows)
        ranks = (season_position_ranks(year, position, played.get(year, []))
                 .get(year_rows[0].player_sleeper_id, {})) if position else {}
        team_order = list(OrderedDict.fromkeys(r.sleeper_roster_id for r in year_rows))
        seasons.append({
            'year': year,
            'teams': [team_name(rid) for rid in team_order],
            **summary,
            'points_rank': ranks.get('points_rank'),
            'ppg_rank': ranks.get('ppg_rank'),
        })

        mine = {r.week: r for r in year_rows}
        logs[str(year)] = [{
            'week': wk,
            'on_roster': wk in mine,
            'played': did_play(mine[wk]) if wk in mine else None,
            'started': bool(mine[wk].is_starter) if wk in mine else False,
            'points': round(float(mine[wk].points or 0), 1) if wk in mine else None,
        } for wk in played.get(year, [])]

    seasons.reverse()
    total = _summarize(rows)
    total['teams'] = len({r.sleeper_roster_id for r in rows})
    return {'seasons': seasons, 'total': total}, logs


def recent_form(rows, n=6):
    """His last n games actually played on a league roster, oldest first, with their average."""
    last = [r for r in rows if did_play(r)][-n:]
    weeks = [{'year': r.year, 'week': r.week, 'points': round(float(r.points or 0), 1),
              'started': bool(r.is_starter)} for r in last]
    average = round(sum(w['points'] for w in weeks) / len(weeks), 1) if weeks else None
    return {'weeks': weeks, 'average': average}


def team_stints(rows, team_info, latest_played, current_roster_id=None):
    """Per-team totals in order of first appearance. Starts, points and PPG count only games
    he played and started there; weeks_on_roster counts every week. A stint is current only
    if it's his team today and he was on it in the latest played week (an offseason trade
    ends it)."""
    # Consecutive runs on the same roster: a second spell with a team is its own stint.
    runs = []
    for r in rows:
        if runs and runs[-1][0] == r.sleeper_roster_id:
            runs[-1][1].append(r)
        else:
            runs.append((r.sleeper_roster_id, [r]))

    stints = []
    for i, (rid, team_rows) in enumerate(runs):
        started = [r for r in team_rows if r.is_starter and did_play(r)]
        points = sum(float(r.points or 0) for r in started)
        first, last = team_rows[0], team_rows[-1]
        info = team_info(rid)
        stints.append({
            'team': info,
            'weeks_on_roster': len(team_rows),
            'starts': len(started),
            'points': round(points, 1),
            'ppg': round(points / len(started), 1) if started else None,
            'first': {'year': first.year, 'week': first.week},
            'last': {'year': last.year, 'week': last.week},
            'is_current': (i == len(runs) - 1 and rid == current_roster_id
                           and (last.year, last.week) == latest_played),
        })
    return stints


def championships(sleeper_id, title_weeks, team_info):
    """Seasons where the player was on the champion's roster in the title-game week."""
    if not title_weeks:
        return []
    rows = (PlayerWeeklyStats.query
            .filter(PlayerWeeklyStats.player_sleeper_id == sleeper_id,
                    PlayerWeeklyStats.year.in_(list(title_weeks)))
            .all())
    titles = []
    for r in rows:
        champ_roster, week = title_weeks[r.year]
        if r.week == week and r.sleeper_roster_id == champ_roster:
            titles.append({'year': r.year, 'team': team_info(champ_roster)})
    titles.sort(key=lambda t: -t['year'])
    return titles


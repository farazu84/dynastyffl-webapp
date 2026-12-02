"""
Check that every league week with player stats counts as played.

Profile stats and trade-tree production only count PlayerWeeklyStats rows in a played
week: one with a completed Matchups row (or, this season, before the current week). A
season whose matchups were never backfilled, or never flagged completed, silently shows
zero production. This lists those weeks.

Weeks after a season's last league matchup (NFL week 18 lineups Sleeper keeps after our
season ends) are expected to be missing and are not reported.

Run from the lhsffl-servers directory (needs the DB_* environment variables):
    venv/bin/python -m app.scripts.check_played_weeks

Fix a reported season with the matchups backfill (Admin > Backfill > matchups, for that
year). Exit code 0 when nothing is missing, 1 otherwise.
"""
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from sqlalchemy import func  # noqa: E402

from app import create_app, db  # noqa: E402
from app.models.matchups import Matchups  # noqa: E402
from app.models.player_weekly_stats import PlayerWeeklyStats  # noqa: E402
from app.models.league_state import LeagueState  # noqa: E402
from app.logic.superlatives import _played_year_weeks  # noqa: E402


def missing_weeks():
    """{year: [week]} of league weeks with stats rows that don't count as played."""
    played = set(_played_year_weeks())
    state = LeagueState.query.filter_by(current=True).first()
    now = (state.year, state.week) if state else (None, None)
    last_week = dict(db.session.query(Matchups.year, func.max(Matchups.week))
                     .filter(Matchups.sleeper_matchup_id.isnot(None)).group_by(Matchups.year).all())
    missing = defaultdict(list)
    stat_weeks = db.session.query(PlayerWeeklyStats.year, PlayerWeeklyStats.week).distinct().all()
    for year, week in sorted(stat_weeks):
        if (year, week) in played or (now[0] is not None and (year, week) >= now):
            continue  # played, or the current week / a future one
        if year in last_week and week > last_week[year]:
            continue  # after the league season ended
        missing[year].append(week)
    return dict(missing)


def main():
    app = create_app()
    with app.app_context():
        missing = missing_weeks()
    if not missing:
        print('Every league week with player stats counts as played.')
        return 0
    for year, weeks in sorted(missing.items()):
        print(f'{year}: weeks {weeks} have player stats but no completed matchup')
    return 1


if __name__ == '__main__':
    sys.exit(main())

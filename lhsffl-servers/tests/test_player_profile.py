from datetime import date, datetime

import pytest

from tests.conftest import (
    make_team, make_player, make_transaction, make_roster, make_player_move, make_pick_move,
    make_draft_pick, make_league_state, seed_matchup, seed_playoff, seed_stat,
)


@pytest.fixture(autouse=True)
def _clear_rank_cache():
    from app.logic import player_stats
    player_stats._rank_cache.clear()
    yield
    player_stats._rank_cache.clear()


def _faab(db, transaction_id, sender_roster, amount):
    from app.models.transaction_waiver_budget import TransactionWaiverBudget
    db.session.add(TransactionWaiverBudget(transaction_id=transaction_id,
                                           sleeper_roster_id=sender_roster, amount=amount))


def _profile(client, sid):
    r = client.get(f'/v1/players/{sid}/profile')
    assert r.status_code == 200
    body = r.get_json()
    assert body['success'] is True
    return body


@pytest.fixture
def scenario(db):
    """2025 season, weeks 1-5 played. Teams: Sharks (roster 1), Jets (2), Bears (3).

    101 Matthew Golden (WR): rookie pick 1.07 by Sharks; traded Sharks -> Jets on Sep 16
        for a 2026 1st + $15 FAAB.
        wk1 bench 5, wk2 start 10 (Sharks); wk3 start 20, wk4 started on a bye,
        wk5 start 13 (Jets); a zero row in unplayed wk6 must be ignored.
    105 Rival Receiver (WR): starts weeks 1-5 for Bears at 15, out-ranking Golden;
        dropped by Bears on Oct 1 for 104 Other Guy (a waiver claim).
    Jets beat Bears in the week-5 title game, so Golden is a 2025 champion.
    """
    make_team(db, 1, 1, 'Sharks')
    make_team(db, 2, 2, 'Jets')
    make_team(db, 3, 3, 'Bears')
    golden = make_player(db, 101, 101, 'Matthew', 'Golden', 'WR')
    golden.team_id = 2
    golden.player_number = 22
    golden.injury_status = 'Questionable'
    golden.injury_body_part = 'Hamstring'
    make_player(db, 104, 104, 'Other', 'Guy', 'WR')
    make_player(db, 105, 105, 'Rival', 'Receiver', 'WR')

    make_draft_pick(db, 2025, 1, 1, 7, player_sleeper_id=101)

    make_transaction(db, 1, txn_type='trade', year=2025, week=2, created_at=datetime(2025, 9, 16, 12))
    make_roster(db, 1, 1)
    make_roster(db, 1, 2)
    make_player_move(db, 1, 101, 2, 'add')
    make_player_move(db, 1, 101, 1, 'drop')
    make_pick_move(db, 1, 2026, 1, 2, owner_id=1, previous_owner_id=2)
    _faab(db, 1, 2, 15)

    make_transaction(db, 2, txn_type='waiver', year=2025, week=4, created_at=datetime(2025, 10, 1, 9))
    make_player_move(db, 2, 104, 3, 'add')
    make_player_move(db, 2, 105, 3, 'drop')

    for week in (1, 2, 3, 4, 5):
        seed_matchup(db, 2025, week, 1, 2, 3, 100, 90)
        seed_stat(db, 2025, week, 3, 105, 15.0, True, played=True)
    seed_stat(db, 2025, 1, 1, 101, 5.0, False, played=True)
    seed_stat(db, 2025, 2, 1, 101, 10.0, True, played=True)
    seed_stat(db, 2025, 3, 2, 101, 20.0, True, played=True)
    seed_stat(db, 2025, 4, 2, 101, 0.0, True, played=False)
    seed_stat(db, 2025, 5, 2, 101, 13.0, True, played=True)
    seed_stat(db, 2025, 6, 2, 101, 0.0, False)

    seed_playoff(db, 2025, 1, 1, 2, 3, winner=2, loser=3, placement=1)
    db.session.commit()

    from app.logic.player_values.upsert import upsert_values
    upsert_values([
        {'source': 'ktc', 'sleeper_id': 101, 'date': d, 'value': v, 'overall_rank': o, 'positional_rank': p}
        for d, v, o, p in [(date(2026, 5, 20), 3488, 112, 41), (date(2026, 10, 28), 4412, 55, 24),
                           (date(2026, 11, 27), 5831, 34, 15)]
    ])


class TestProfile:
    def test_header(self, client, scenario):
        body = _profile(client, 101)
        player = body['player']
        assert (player['first_name'], player['last_name'], player['position']) == ('Matthew', 'Golden', 'WR')
        assert player['number'] == 22
        assert player['league_team'] == 'Jets'
        assert player['injury'] == {'status': 'Questionable', 'body_part': 'Hamstring', 'practice': None}
        assert body['draft']['pick'] == '1.07'
        assert body['draft']['draft'] == '2025 rookie draft'
        assert body['draft']['team']['name'] == 'Sharks'
        assert body['titles'] == [{'year': 2025, 'team': {'team_id': 2, 'name': 'Jets', 'roster_id': 2}}]

    def test_overview(self, client, scenario):
        body = _profile(client, 101)
        season = body['season']
        assert (season['year'], season['games'], season['starts'], season['points'], season['ppg']) \
            == (2025, 4, 3, 48.0, 12.0)
        assert (season['points_rank'], season['ppg_rank']) == (2, 2)
        assert body['career']['total']['starts'] == 3
        assert body['career']['total']['points_per_start'] == 14.3
        assert [w['week'] for w in body['recent']['weeks']] == [1, 2, 3, 5]   # the bye is skipped
        assert body['recent']['average'] == 12.0
        assert body['latest_move']['transaction_id'] == 1

    def test_value(self, client, scenario):
        ktc = _profile(client, 101)['ktc']
        assert (ktc['value'], ktc['overall_rank'], ktc['positional_rank']) == (5831, 34, 15)
        assert ktc['change_30d'] == {'value': 1419, 'percent': 32, 'since': '2026-10-28'}
        assert ktc['change_6m']['value'] == 2343

        chart = client.get('/v1/players/101/value-history').get_json()
        assert [p['d'] for p in chart['points']] == ['2026-05-20', '2026-10-28', '2026-11-27']
        assert chart['moves'] == [
            {'type': 'rookie_draft', 'date': '2025-05-01', 'estimated_date': True,
             'title': 'Pick 1.07 · Sharks', 'transaction_id': None},
            {'type': 'trade', 'date': '2025-09-16', 'estimated_date': False,
             'title': 'Sharks → Jets', 'transaction_id': 1},
        ]
        assert chart['attribution']['name'] == 'KeepTradeCut'

    def test_stats(self, client, scenario):
        body = _profile(client, 101)
        assert body['season']['teams'] == ['Sharks', 'Jets']
        assert body['season']['weeks_on_roster'] == 5
        log = body['game_logs']['2025']
        assert [w['week'] for w in log] == [1, 2, 3, 4, 5]
        assert [w['started'] for w in log] == [False, True, True, True, True]
        assert [w['played'] for w in log] == [True, True, True, False, True]

    def test_history(self, client, scenario):
        body = _profile(client, 101)
        history = body['history']
        assert [h['type'] for h in history] == ['rookie_draft', 'trade']
        trade = history[1]
        assert (trade['title'], trade['date']) == ('Sharks → Jets', '2025-09-16')
        sides = {s['team']['name']: s['received'] for s in trade['sides']}
        assert sides['Jets'] == [{'kind': 'player', 'position': 'WR', 'name': 'Matthew Golden',
                                  'sleeper_id': 101, 'is_subject': True}]
        assert sides['Sharks'] == [{'kind': 'pick', 'label': '2026 1st'}, {'kind': 'faab', 'label': '$15 FAAB'}]

        teams = [(t['team']['name'], t['weeks_on_roster'], t['starts'], t['points'], t['ppg'],
                  t['start_date'], t['end_date'], t['is_current']) for t in body['teams']]
        assert teams == [('Sharks', 2, 1, 10.0, 10.0, '2025-05-01', '2025-09-16', False),
                         ('Jets', 3, 2, 33.0, 16.5, '2025-09-16', None, True)]
        assert body['honors'][0]['label'] == '2025 Champion'

        assert [(h['type'], h['title']) for h in _profile(client, 105)['history']] \
            == [('drop', 'Dropped by Bears for Other Guy')]
        assert _profile(client, 104)['history'][0]['title'] == 'Claimed off waivers by Bears'

    def test_offseason_move_ends_the_current_stint(self, client, db, scenario):
        from app.models.players import Players
        Players.query.filter_by(sleeper_id=101).one().team_id = 3   # now on Bears, no games yet
        db.session.commit()
        assert [t['is_current'] for t in _profile(client, 101)['teams']] == [False, False]

    def test_three_team_trade_with_a_used_pick(self, client, db):
        for tid, name in ((1, 'Sharks'), (2, 'Jets'), (3, 'Bears')):
            make_team(db, tid, tid, name)
        make_player(db, 101, 101, 'Matthew', 'Golden', 'WR')
        make_player(db, 102, 102, 'Bucky', 'Irving', 'RB')
        make_player(db, 103, 103, 'Jake', 'Ferguson', 'TE')
        make_player(db, 301, 301, 'Ashton', 'Jeanty', 'RB')
        make_draft_pick(db, 2025, 1, 2, 1, player_sleeper_id=301)
        make_transaction(db, 9, txn_type='trade', year=2024, week=8, created_at=datetime(2024, 10, 30))
        for rid in (1, 2, 3):
            make_roster(db, 9, rid)
        make_player_move(db, 9, 102, 1, 'add')
        make_player_move(db, 9, 102, 3, 'drop')
        make_player_move(db, 9, 101, 3, 'add')
        make_player_move(db, 9, 101, 2, 'drop')
        make_player_move(db, 9, 103, 2, 'add')
        make_player_move(db, 9, 103, 1, 'drop')
        make_pick_move(db, 9, 2025, 1, 2, owner_id=1, previous_owner_id=2)
        _faab(db, 9, 2, 10)
        db.session.commit()

        trade = _profile(client, 102)['history'][0]
        sides = {s['team']['name']: [a.get('name') or a.get('label') for a in s['received']]
                 for s in trade['sides']}
        assert sides == {'Sharks': ['Bucky Irving', '2025 1st (1.01 · Ashton Jeanty)'],
                         'Jets': ['Jake Ferguson', '$10 FAAB sent'],
                         'Bears': ['Matthew Golden']}

    def test_current_season_counts_before_weeks_are_flagged_complete(self, client, db):
        from app.models.matchups import Matchups
        make_team(db, 1, 1, 'Sharks')
        make_team(db, 2, 2, 'Jets')
        make_player(db, 101, 101, 'Matthew', 'Golden', 'WR')
        make_league_state(db, year=2026, week=3)
        for week in (1, 2, 3):
            db.session.add(Matchups(year=2026, week=week, sleeper_matchup_id=1, sleeper_roster_id=1,
                                    opponent_sleeper_roster_id=2, points_for=0, points_against=0,
                                    completed=False))
        seed_stat(db, 2026, 1, 1, 101, 12.0, True)
        seed_stat(db, 2026, 2, 1, 101, 8.0, True)
        seed_stat(db, 2026, 3, 1, 101, 0.0, True)    # week 3 is in progress: not counted yet
        db.session.commit()

        body = _profile(client, 101)
        assert (body['season']['year'], body['season']['games'], body['season']['points']) == (2026, 2, 20.0)
        assert [w['week'] for w in body['game_logs']['2026']] == [1, 2]

    def test_player_with_no_league_history(self, client, db):
        make_player(db, 200, 200, 'Never', 'Rostered', 'TE')
        db.session.commit()
        body = _profile(client, 200)
        assert body['history'] == [] and body['teams'] == [] and body['season'] is None
        assert body['ktc'] is None and body['latest_move'] is None

    def test_unknown_player_404(self, client, db):
        assert client.get('/v1/players/999999/profile').status_code == 404


def test_weekly_stats_sync_stores_played_and_moves_traded_players(db, monkeypatch):
    """Re-syncing a week after a trade moves the player to his new roster (no stale row on
    the old one) and records who actually played from Sleeper's weekly stats."""
    from sqlalchemy import text
    from app.logic import history
    from app.models.player_weekly_stats import PlayerWeeklyStats
    # The production upsert is MySQL-only; same statement in SQLite syntax.
    monkeypatch.setattr(history, '_PLAYER_STAT_UPSERT', text("""
        INSERT INTO PlayerWeeklyStats (year, week, sleeper_roster_id, player_sleeper_id, points, is_starter, played)
        VALUES (:year, :week, :sleeper_roster_id, :player_sleeper_id, :points, :is_starter, :played)
        ON CONFLICT (year, week, sleeper_roster_id, player_sleeper_id)
        DO UPDATE SET points = excluded.points, is_starter = excluded.is_starter,
                      played = COALESCE(excluded.played, played)"""))

    class StatsResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {'6801': {'gp': 1.0}, '2216': {'gms_active': 0}}

    monkeypatch.setattr(history.requests, 'get', lambda *a, **k: StatsResp())

    before = [{'roster_id': 1, 'players_points': {'6801': 0.0, '2216': 0.0}, 'starters': ['6801']}]
    after = [{'roster_id': 1, 'players_points': {'2216': 0.0}, 'starters': ['2216']},
             {'roster_id': 5, 'players_points': {'6801': 12.3}, 'starters': ['6801']}]
    history._upsert_week_player_stats(2026, 11, before)
    db.session.commit()
    history._upsert_week_player_stats(2026, 11, after)
    db.session.commit()

    rows = {(r.sleeper_roster_id, r.player_sleeper_id): (r.points, r.played)
            for r in PlayerWeeklyStats.query.filter_by(year=2026, week=11).all()}
    assert rows == {(1, 2216): (0.0, False), (5, 6801): (12.3, True)}

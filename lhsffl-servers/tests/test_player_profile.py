"""Tests for the full player profile (GET /v1/players/<id>/profile) and its builders.

Scenario (2025 season, weeks 1-4 played):
  Teams: Sharks (roster 1), Jets (roster 2), Bears (roster 3)
  101 Matthew Golden (WR) - rookie pick 1.07 by Sharks; traded Sharks -> Jets on Sep 16
        for a 2026 1st + $15 FAAB; wk1 bench 5 / wk2 start 10 (Sharks), wk3 start 20 /
        wk4 bench 8 (Jets); a zero row in unplayed wk5 must be ignored.
  105 Rival Receiver (WR) - starts all 4 weeks for Bears at 15 -> out-ranks Golden.
  Jets beat Bears in the week-4 title game -> Golden (on the Jets roster) is a 2025 champion.
"""
from datetime import date, datetime

import pytest

from tests.conftest import (
    make_team, make_player, make_transaction, make_roster, make_player_move, make_pick_move,
    make_draft_pick, seed_matchup, seed_playoff, seed_stat,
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


@pytest.fixture
def scenario(db):
    make_team(db, 1, 1, 'Sharks')
    make_team(db, 2, 2, 'Jets')
    make_team(db, 3, 3, 'Bears')
    golden = make_player(db, 101, 101, 'Matthew', 'Golden', 'WR')
    golden.team_id = 2
    golden.player_number = 22
    golden.injury_status = 'Questionable'
    golden.injury_body_part = 'Hamstring'
    make_player(db, 102, 102, 'Bucky', 'Irving', 'RB')
    make_player(db, 103, 103, 'Jake', 'Ferguson', 'TE')
    make_player(db, 104, 104, 'Other', 'Guy', 'WR')
    make_player(db, 105, 105, 'Rival', 'Receiver', 'WR')

    make_draft_pick(db, 2025, 1, 1, 7, player_sleeper_id=101)

    # Sharks -> Jets: Golden for a 2026 1st and $15 FAAB (sent by the Jets).
    make_transaction(db, 1, txn_type='trade', year=2025, week=2, created_at=datetime(2025, 9, 16, 12))
    make_roster(db, 1, 1)
    make_roster(db, 1, 2)
    make_player_move(db, 1, 101, 2, 'add')
    make_player_move(db, 1, 101, 1, 'drop')
    make_pick_move(db, 1, 2026, 1, 2, owner_id=1, previous_owner_id=2)
    _faab(db, 1, 2, 15)

    # Bears claim Other Guy off waivers, dropping Rival Receiver.
    make_transaction(db, 2, txn_type='waiver', year=2025, week=4, created_at=datetime(2025, 10, 1, 9))
    make_player_move(db, 2, 104, 3, 'add')
    make_player_move(db, 2, 105, 3, 'drop')

    for week in (1, 2, 3, 4):
        seed_matchup(db, 2025, week, 1, 2, 3, 100, 90)
    seed_stat(db, 2025, 1, 1, 101, 5.0, False)
    seed_stat(db, 2025, 2, 1, 101, 10.0, True)
    seed_stat(db, 2025, 3, 2, 101, 20.0, True)
    seed_stat(db, 2025, 4, 2, 101, 8.0, False)
    seed_stat(db, 2025, 5, 2, 101, 0.0, False)   # unplayed week: ignored
    for week in (1, 2, 3, 4):
        seed_stat(db, 2025, week, 3, 105, 15.0, True)

    seed_playoff(db, 2025, 1, 1, 2, 3, winner=2, loser=3, placement=1)
    db.session.commit()

    from app.logic.player_values.upsert import upsert_values
    upsert_values([
        {'source': 'ktc', 'sleeper_id': 101, 'date': d, 'value': v, 'overall_rank': o, 'positional_rank': p}
        for d, v, o, p in [(date(2026, 5, 20), 3488, 112, 41), (date(2026, 10, 28), 4412, 55, 24),
                           (date(2026, 11, 27), 5831, 34, 15)]
    ])


def _profile(client, sid):
    r = client.get(f'/v1/players/{sid}/profile')
    assert r.status_code == 200
    body = r.get_json()
    assert body['success'] is True
    return body


class TestProfileEndpoint:
    def test_header_and_draft(self, client, scenario):
        body = _profile(client, 101)
        assert body['player']['number'] == 22
        assert body['player']['league_team'] == 'Jets'
        assert body['player']['injury'] == {'status': 'Questionable', 'body_part': 'Hamstring', 'practice': None}
        assert body['draft']['pick'] == '1.07'
        assert body['draft']['draft'] == '2025 rookie draft'
        assert body['draft']['team']['name'] == 'Sharks'

    def test_trade_lists_every_side(self, client, scenario):
        history = _profile(client, 101)['history']
        assert [h['type'] for h in history] == ['rookie_draft', 'trade']
        trade = history[1]
        assert trade['title'] == 'Sharks → Jets'
        assert trade['date'] == '2025-09-16'
        sides = {s['team']['name']: s['received'] for s in trade['sides']}
        assert sides['Jets'] == [{'kind': 'player', 'position': 'WR', 'name': 'Matthew Golden',
                                  'sleeper_id': 101, 'is_subject': True}]
        assert sides['Sharks'] == [{'kind': 'pick', 'label': '2026 1st'}, {'kind': 'faab', 'label': '$15 FAAB'}]

    def test_latest_move_is_the_trade_to_current_team(self, client, scenario):
        body = _profile(client, 101)
        assert body['latest_move']['transaction_id'] == 1

    def test_career_ranks_and_game_log(self, client, scenario):
        body = _profile(client, 101)
        season = body['season']
        assert (season['year'], season['games'], season['starts'], season['points']) == (2025, 4, 2, 43.0)
        assert (season['points_rank'], season['ppg_rank']) == (2, 2)
        assert season['teams'] == ['Sharks', 'Jets']
        log = body['game_logs']['2025']
        assert [w['week'] for w in log] == [1, 2, 3, 4]
        assert [w['started'] for w in log] == [False, True, True, False]
        assert body['recent']['average'] == 10.8

    def test_team_stints_count_starts_and_weeks(self, client, scenario):
        teams = _profile(client, 101)['teams']
        assert [(t['team']['name'], t['weeks_on_roster'], t['starts'], t['points'], t['ppg'], t['is_current'])
                for t in teams] == [('Sharks', 2, 1, 10.0, 10.0, False), ('Jets', 2, 1, 20.0, 20.0, True)]

    def test_stint_dates_come_from_the_moves(self, client, scenario):
        teams = _profile(client, 101)['teams']
        # Sharks: from his rookie draft (May of the season) until the Sep 16 trade.
        assert (teams[0]['start_date'], teams[0]['end_date']) == ('2025-05-01', '2025-09-16')
        # Jets: from the trade, still there.
        assert (teams[1]['start_date'], teams[1]['end_date']) == ('2025-09-16', None)

    def test_second_spell_with_a_team_is_its_own_stint(self, client, db, scenario):
        make_player(db, 106, 106, 'Boom', 'Erang', 'RB')
        seed_stat(db, 2025, 1, 1, 106, 3.0, False)
        seed_stat(db, 2025, 2, 2, 106, 4.0, False)
        seed_stat(db, 2025, 3, 1, 106, 5.0, True)
        db.session.commit()
        teams = _profile(client, 106)['teams']
        assert [(t['team']['name'], t['weeks_on_roster']) for t in teams] == [('Sharks', 1), ('Jets', 1), ('Sharks', 1)]

    def test_offseason_move_ends_the_current_stint(self, client, db, scenario):
        from app.models.players import Players
        Players.query.filter_by(sleeper_id=101).one().team_id = 3   # now on Bears, no games yet
        db.session.commit()
        teams = _profile(client, 101)['teams']
        assert [t['is_current'] for t in teams] == [False, False]

    def test_championship_from_title_week_roster(self, client, scenario):
        body = _profile(client, 101)
        assert body['titles'] == [{'year': 2025, 'team': {'team_id': 2, 'name': 'Jets', 'roster_id': 2}}]
        assert body['honors'][0]['label'] == '2025 Champion'

    def test_ktc_summary_changes(self, client, scenario):
        ktc = _profile(client, 101)['ktc']
        assert (ktc['value'], ktc['overall_rank'], ktc['positional_rank']) == (5831, 34, 15)
        assert ktc['change_30d'] == {'value': 1419, 'percent': 32, 'since': '2026-10-28'}
        assert ktc['change_6m']['value'] == 2343

    def test_waiver_drop_names_the_replacement(self, client, scenario):
        history = _profile(client, 105)['history']
        assert [(h['type'], h['title']) for h in history] == [('drop', 'Dropped by Bears for Other Guy')]
        assert _profile(client, 104)['history'][0]['title'] == 'Claimed off waivers by Bears'

    def test_unknown_player_404(self, client, db):
        assert client.get('/v1/players/999999/profile').status_code == 404

    def test_player_with_no_league_history(self, client, db):
        make_player(db, 200, 200, 'Never', 'Rostered', 'TE')
        db.session.commit()
        body = _profile(client, 200)
        assert body['history'] == [] and body['teams'] == [] and body['season'] is None
        assert body['ktc'] is None and body['latest_move'] is None


class TestCurrentSeason:
    def test_current_season_weeks_count_even_if_not_flagged_completed(self, client, db):
        """The daily matchup sync never flagged finished weeks as completed, which hid the
        whole current season. Weeks before the current week must still count as played."""
        from app.models.matchups import Matchups
        from tests.conftest import make_league_state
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


def _sqlite_upsert(monkeypatch):
    """The production upsert is MySQL-only; the same statement in SQLite syntax."""
    from sqlalchemy import text
    from app.logic import history
    monkeypatch.setattr(history, '_PLAYER_STAT_UPSERT', text("""
        INSERT INTO PlayerWeeklyStats (year, week, sleeper_roster_id, player_sleeper_id, points, is_starter, played)
        VALUES (:year, :week, :sleeper_roster_id, :player_sleeper_id, :points, :is_starter, :played)
        ON CONFLICT (year, week, sleeper_roster_id, player_sleeper_id)
        DO UPDATE SET points = excluded.points, is_starter = excluded.is_starter,
                      played = COALESCE(excluded.played, played)"""))


class TestGamesPlayed:
    def test_byes_and_injuries_dont_count_as_games(self, client, db):
        """Mike Evans' case: rostered all season, but out for weeks 3-4."""
        make_team(db, 1, 1, 'Sharks')
        make_player(db, 101, 101, 'Mike', 'Evans', 'WR')
        for week in (1, 2, 3, 4, 5):
            seed_matchup(db, 2026, week, 1, 1, 2, 100, 90)
        seed_stat(db, 2026, 1, 1, 101, 16.0, True, played=True)
        seed_stat(db, 2026, 2, 1, 101, 8.0, True, played=True)
        seed_stat(db, 2026, 3, 1, 101, 0.0, True, played=False)    # started on a bye
        seed_stat(db, 2026, 4, 1, 101, 0.0, False, played=False)   # injured
        seed_stat(db, 2026, 5, 1, 101, 24.0, False, played=True)
        db.session.commit()

        body = _profile(client, 101)
        s = body['season']
        assert (s['weeks_on_roster'], s['games'], s['starts'], s['points'], s['ppg']) == (5, 3, 2, 48.0, 16.0)
        assert s['points_per_start'] == 12.0
        assert [w['played'] for w in body['game_logs']['2026']] == [True, True, False, False, True]
        assert [w['week'] for w in body['recent']['weeks']] == [1, 2, 5]
        assert body['recent']['average'] == 16.0
        team = body['teams'][0]
        assert (team['weeks_on_roster'], team['starts'], team['ppg']) == (5, 2, 12.0)

    def test_unknown_played_falls_back_to_scoring(self, client, db):
        make_team(db, 1, 1, 'Sharks')
        make_player(db, 101, 101, 'Mike', 'Evans', 'WR')
        for week in (1, 2):
            seed_matchup(db, 2026, week, 1, 1, 2, 100, 90)
        seed_stat(db, 2026, 1, 1, 101, 12.0, True)   # played unknown, scored -> a game
        seed_stat(db, 2026, 2, 1, 101, 0.0, True)    # played unknown, 0 pts -> not a game
        db.session.commit()
        s = _profile(client, 101)['season']
        assert (s['games'], s['starts'], s['ppg']) == (1, 1, 12.0)


class TestWeeklyStatsSync:
    def test_resync_removes_stale_row_after_a_trade(self, db, monkeypatch):
        """A week first synced before a trade must not keep the player on his old roster."""
        from sqlalchemy import text
        from app.logic import history
        from app.models.player_weekly_stats import PlayerWeeklyStats
        # The production upsert is MySQL-only; same statement in SQLite syntax.
        _sqlite_upsert(monkeypatch)

        before = [{'roster_id': 1, 'players_points': {'6801': 0.0, '7': 3.0}, 'starters': ['6801']}]
        after = [{'roster_id': 1, 'players_points': {'7': 3.0}, 'starters': []},
                 {'roster_id': 5, 'players_points': {'6801': 12.3}, 'starters': ['6801']}]
        history._upsert_week_player_stats(2026, 11, before, played_ids={6801, 7})
        db.session.commit()
        history._upsert_week_player_stats(2026, 11, after, played_ids={6801, 7})
        db.session.commit()

        rows = {(r.sleeper_roster_id, r.player_sleeper_id): r.points
                for r in PlayerWeeklyStats.query.filter_by(year=2026, week=11).all()}
        assert rows == {(1, 7): 3.0, (5, 6801): 12.3}

    def test_empty_response_deletes_nothing(self, db):
        from app.logic import history
        from app.models.player_weekly_stats import PlayerWeeklyStats
        seed_stat(db, 2026, 11, 1, 6801, 5.0, True)
        db.session.commit()
        history._upsert_week_player_stats(2026, 11, [], played_ids=None)
        db.session.commit()
        assert PlayerWeeklyStats.query.filter_by(year=2026, week=11).count() == 1

    def test_played_flag_from_sleeper_stats_and_kept_when_unknown(self, db, monkeypatch):
        from app.logic import history
        from app.models.player_weekly_stats import PlayerWeeklyStats
        _sqlite_upsert(monkeypatch)
        week = [{'roster_id': 1, 'players_points': {'2216': 0.0, '7': 9.0}, 'starters': ['2216', '7']}]
        history._upsert_week_player_stats(2026, 7, week, played_ids={7})   # 2216 on a bye
        db.session.commit()
        played = {r.player_sleeper_id: r.played for r in PlayerWeeklyStats.query.all()}
        assert played == {2216: False, 7: True}

        # Stats unavailable on a later sync: keep what we knew rather than wiping it.
        history._upsert_week_player_stats(2026, 7, week, played_ids=None)
        db.session.commit()
        assert {r.player_sleeper_id: r.played for r in PlayerWeeklyStats.query.all()} == played

    def test_fetch_played_ids_reads_gp(self, monkeypatch):
        from app.logic import history

        class Resp:
            def raise_for_status(self):
                pass

            def json(self):
                return {'7': {'gp': 1.0, 'pts_ppr': 9}, '2216': {'gms_active': 0}, 'TB': {'gp': 1}}

        monkeypatch.setattr(history.requests, 'get', lambda *a, **k: Resp())
        assert history.fetch_played_player_ids(2026, 7) == {7}


class TestThreeTeamTrade:
    def test_each_team_gets_a_side_and_faab_shows_as_sent(self, client, db):
        for tid, name in ((1, 'Sharks'), (2, 'Jets'), (3, 'Bears')):
            make_team(db, tid, tid, name)
        make_player(db, 102, 102, 'Bucky', 'Irving', 'RB')
        make_player(db, 103, 103, 'Jake', 'Ferguson', 'TE')
        make_player(db, 101, 101, 'Matthew', 'Golden', 'WR')
        make_transaction(db, 9, txn_type='trade', year=2026, week=6, created_at=datetime(2026, 10, 6))
        for rid in (1, 2, 3):
            make_roster(db, 9, rid)
        make_player_move(db, 9, 102, 1, 'add')
        make_player_move(db, 9, 102, 3, 'drop')
        make_player_move(db, 9, 101, 3, 'add')
        make_player_move(db, 9, 101, 2, 'drop')
        make_player_move(db, 9, 103, 2, 'add')
        make_player_move(db, 9, 103, 1, 'drop')
        _faab(db, 9, 2, 10)
        db.session.commit()

        trade = _profile(client, 102)['history'][0]
        sides = {s['team']['name']: [a.get('name') or a.get('label') for a in s['received']] for s in trade['sides']}
        assert sides == {'Sharks': ['Bucky Irving'], 'Jets': ['Jake Ferguson', '$10 FAAB sent'], 'Bears': ['Matthew Golden']}
        assert trade['title'] == 'Bears → Sharks'


class TestUsedPickLabel:
    def test_traded_pick_shows_who_it_became(self, client, db):
        make_team(db, 1, 1, 'Sharks')
        make_team(db, 2, 2, 'Jets')
        make_player(db, 101, 101, 'Matthew', 'Golden', 'WR')
        make_player(db, 301, 301, 'Ashton', 'Jeanty', 'RB')
        make_draft_pick(db, 2025, 1, 2, 1, player_sleeper_id=301)
        make_transaction(db, 5, txn_type='trade', year=2024, week=8, created_at=datetime(2024, 10, 30))
        make_roster(db, 5, 1)
        make_roster(db, 5, 2)
        make_player_move(db, 5, 101, 2, 'add')
        make_player_move(db, 5, 101, 1, 'drop')
        make_pick_move(db, 5, 2025, 1, 2, owner_id=1, previous_owner_id=2)
        db.session.commit()

        trade = _profile(client, 101)['history'][0]
        sharks = next(s for s in trade['sides'] if s['team']['name'] == 'Sharks')
        assert sharks['received'] == [{'kind': 'pick', 'label': '2025 1st (1.01 · Ashton Jeanty)'}]

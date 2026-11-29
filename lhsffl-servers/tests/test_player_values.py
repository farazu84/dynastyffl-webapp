"""Tests for KTC / FantasyCalc value sync, matching, and the player value-history endpoint."""
import os
from datetime import date, datetime

import pytest

from tests.conftest import make_player, make_team, make_transaction, make_player_move

FIXTURES = os.path.join(os.path.dirname(__file__), 'fixtures', 'ktc')


def _fixture(name):
    with open(os.path.join(FIXTURES, name)) as f:
        return f.read()


class FakeKtcClient:
    """Serves the rankings fixture as page 0, empty pages after, and the player fixture for any slug."""

    def __init__(self):
        self.player_page_calls = []

    def rankings_page(self, page):
        return _fixture('rankings_page.html') if page == 0 else '<html></html>'

    def player_page(self, slug):
        self.player_page_calls.append(slug)
        return _fixture('player_page.html')


# ── Parsing ────────────────────────────────────────────────────────────────

class TestKtcParse:
    def test_rankings_page_parses_players_and_skips_picks(self):
        from app.logic.player_values.ktc_parse import parse_rankings_page
        rows = parse_rankings_page(_fixture('rankings_page.html'))
        assert [r['ktc_player_id'] for r in rows] == [1004, 1871]
        assert rows[1] == {
            'ktc_player_id': 1871, 'slug': 'matthew-golden-1871', 'name': 'Matthew Golden',
            'position': 'WR', 'overall_rank': 34, 'positional_rank': 15, 'value': 5831,
        }

    def test_player_history_parses_daily_points(self):
        from app.logic.player_values.ktc_parse import parse_player_history
        points = parse_player_history(_fixture('player_page.html'))
        assert len(points) == 3
        assert points[0] == {'date': date(2021, 3, 18), 'value': 7353, 'overall_rank': 20, 'positional_rank': 10}
        assert points[-1]['date'] == date(2026, 11, 27)

    def test_player_history_without_data_raises(self):
        from app.logic.player_values.ktc_parse import parse_player_history
        with pytest.raises(ValueError):
            parse_player_history('<html></html>')

    def test_birthday_comes_from_the_page_player_not_other_lists(self):
        from app.logic.player_values.ktc_parse import parse_player_birthday
        assert parse_player_birthday(_fixture('player_page.html')) == date(2000, 3, 1)


# ── Matching ───────────────────────────────────────────────────────────────

class _P:
    def __init__(self, sleeper_id, position, birth_date, first_name='First', last_name='Last'):
        self.sleeper_id, self.position, self.birth_date = sleeper_id, position, birth_date
        self.first_name, self.last_name = first_name, last_name


class TestMatching:
    def test_override_beats_dynastyprocess(self):
        from app.logic.player_values.matching import match_by_ids
        assert match_by_ids(1004, {1004: 1}, overrides={1004: 2}) == (2, 'override')

    def test_dynastyprocess_match(self):
        from app.logic.player_values.matching import match_by_ids
        assert match_by_ids(1004, {1004: 1}, overrides={}) == (1, 'dynastyprocess')
        assert match_by_ids(9, {1004: 1}, overrides={}) == (None, None)

    def test_normalize_name(self):
        from app.logic.player_values.matching import normalize_name
        assert normalize_name("Ja'Marr Chase") == 'jamarr chase'
        assert normalize_name('Kenneth Walker III') == 'kenneth walker'
        assert normalize_name('Amon-Ra St. Brown') == 'amon ra st brown'
        assert normalize_name('A.J. Brown Jr.') == 'aj brown'

    def test_birthday_needs_matching_last_name(self):
        from app.logic.player_values.matching import PlayerIndex, match_fallback
        index = PlayerIndex([_P(1, 'WR', '2000-03-01', 'Matthew', 'Golden')])
        assert match_fallback('Matthew Golden', 'WR', date(2000, 3, 1), index) == (1, 'birthdate')
        # A lone candidate who is clearly someone else (the Darius Cooper / Savion Williams case).
        assert match_fallback('Darius Cooper', 'WR', date(2000, 3, 1), index) == (None, None)
        assert match_fallback('Matthew Golden', 'QB', date(2000, 3, 1), index) == (None, None)

    def test_last_name_breaks_shared_birthday_ties(self):
        from app.logic.player_values.matching import PlayerIndex, match_fallback
        index = PlayerIndex([
            _P(4972, 'QB', '1995-07-17', 'Mason', 'Rudolph'),
            _P(5142, 'QB', '1995-07-17', 'Kurt', 'Benkert'),
        ])
        assert match_fallback('Mason Rudolph', 'QB', date(1995, 7, 17), index) == (4972, 'birthdate')

    def test_true_ties_stay_unmatched(self):
        from app.logic.player_values.matching import PlayerIndex, match_fallback
        index = PlayerIndex([
            _P(1, 'RB', '1999-01-01', 'Mike', 'Smith'),
            _P(2, 'RB', '1999-01-01', 'Tom', 'Smith'),
        ])
        assert match_fallback('Mike Smith', 'RB', date(1999, 1, 1), index) == (None, None)

    def test_claimed_ids_are_never_reused(self):
        from app.logic.player_values.matching import PlayerIndex, match_fallback
        index = PlayerIndex([_P(1, 'WR', '2000-03-01', 'Matthew', 'Golden')])
        assert match_fallback('Matthew Golden', 'WR', date(2000, 3, 1), index, claimed={1}) == (None, None)

    def test_name_step_when_sleeper_has_no_birthday(self):
        from app.logic.player_values.matching import PlayerIndex, match_fallback
        index = PlayerIndex([_P(13150, 'WR', None, 'Darius', 'Cooper')])
        assert match_fallback('Darius Cooper', 'WR', date(2001, 11, 22), index) == (13150, 'name')

    def test_name_step_rejects_conflicting_birthdays(self):
        from app.logic.player_values.matching import PlayerIndex, match_fallback
        index = PlayerIndex([_P(7, 'RB', '1990-01-01', 'Michael', 'Carter')])
        assert match_fallback('Michael Carter', 'RB', date(1999, 5, 7), index) == (None, None)
        assert match_fallback('Michael Carter', 'RB', None, index) == (7, 'name')


# ── Sync ───────────────────────────────────────────────────────────────────

@pytest.fixture
def ktc_players(db, monkeypatch):
    """Chase (101) matches via DynastyProcess; Golden (102) only via birthday."""
    make_player(db, 101, 101, "Ja'Marr", 'Chase', 'WR')
    golden = make_player(db, 102, 102, 'Matthew', 'Golden', 'WR')
    golden.birth_date = '2000-03-01'
    db.session.commit()
    from app.logic.player_values import clients
    monkeypatch.setattr(clients, 'fetch_dynastyprocess_ktc_map', lambda: {1004: 101})


class TestSyncKtc:
    def test_matches_stores_today_and_backfills(self, db, ktc_players):
        from app.logic.player_values.sync import sync_ktc
        from app.models.ktc_players import KtcPlayers
        from app.models.player_value_history import PlayerValueHistory

        client = FakeKtcClient()
        result = sync_ktc(client=client)

        chase, golden = db.session.get(KtcPlayers, 1004), db.session.get(KtcPlayers, 1871)
        assert (chase.sleeper_id, chase.match_method) == (101, 'dynastyprocess')
        assert (golden.sleeper_id, golden.match_method) == (102, 'birthdate')
        assert chase.history_backfilled_at and golden.history_backfilled_at
        assert result['unmatched'] == [] and result['histories_pending'] == 0

        history_dates = {date(2021, 3, 18), date(2021, 3, 19), date(2026, 11, 27)}
        expected = len(history_dates | {datetime.utcnow().date()})
        for sid in (101, 102):
            assert PlayerValueHistory.query.filter_by(source='ktc', sleeper_id=sid).count() == expected

        today = PlayerValueHistory.query.filter_by(
            source='ktc', sleeper_id=102, date=datetime.utcnow().date()).one()
        if today.date != date(2026, 11, 27):  # the fixture's own history covers that day
            assert (today.value, today.overall_rank, today.positional_rank) == (5831, 34, 15)

    def test_second_run_adds_nothing_and_skips_finished_players(self, db, ktc_players):
        from app.logic.player_values.sync import sync_ktc
        from app.models.player_value_history import PlayerValueHistory

        sync_ktc(client=FakeKtcClient())
        before = PlayerValueHistory.query.count()

        client = FakeKtcClient()
        sync_ktc(client=client)
        assert PlayerValueHistory.query.count() == before
        assert client.player_page_calls == []

    def test_unmatched_players_are_reported(self, db, monkeypatch):
        from app.logic.player_values import clients
        from app.logic.player_values.sync import sync_ktc
        monkeypatch.setattr(clients, 'fetch_dynastyprocess_ktc_map', lambda: {})

        result = sync_ktc(client=FakeKtcClient())
        assert len(result['unmatched']) == 2
        assert result['matched'] == 0

    def test_daily_limits_cap_player_page_fetches(self, db, ktc_players):
        from app.logic.player_values.sync import sync_ktc
        client = FakeKtcClient()
        result = sync_ktc(client=client, backfill_limit=0, birthday_limit=0)
        assert client.player_page_calls == []
        assert result['histories_pending'] == 2  # both matched (Golden by name), no history yet

    def test_wrong_fallback_match_is_repaired(self, db, ktc_players):
        """Golden (KTC 1871) was wrongly matched to Chase's Sleeper id. The next run moves him
        to his own player, deletes the rows written under Chase's id, and re-backfills Chase."""
        from app.logic.player_values.sync import sync_ktc
        from app.logic.player_values.upsert import upsert_values
        from app.models.ktc_players import KtcPlayers
        from app.models.player_value_history import PlayerValueHistory

        sync_ktc(client=FakeKtcClient())
        golden = db.session.get(KtcPlayers, 1871)
        golden.sleeper_id, golden.match_method = 101, 'birthdate'
        upsert_values([{'source': 'ktc', 'sleeper_id': 101, 'date': date(2019, 1, 1), 'value': 1,
                        'overall_rank': None, 'positional_rank': None}])
        db.session.commit()

        client = FakeKtcClient()
        sync_ktc(client=client)

        assert (golden.sleeper_id, golden.match_method) == (102, 'birthdate')
        assert db.session.get(KtcPlayers, 1004).history_backfilled_at is not None
        # Chase is re-backfilled; Golden's corrected match fetches his own history.
        assert sorted(client.player_page_calls) == ['ja-marr-chase-1004', 'matthew-golden-1871']
        assert PlayerValueHistory.query.filter_by(
            source='ktc', sleeper_id=101, date=date(2019, 1, 1)).count() == 0

    def test_empty_rankings_raise(self, db, ktc_players):
        from app.logic.player_values.sync import sync_ktc

        class Empty(FakeKtcClient):
            def rankings_page(self, page):
                return '<html></html>'

        with pytest.raises(RuntimeError):
            sync_ktc(client=Empty())


class TestSyncFantasyCalc:
    def test_stores_players_and_skips_picks(self, db, monkeypatch):
        from app.logic.player_values import clients
        from app.logic.player_values.sync import sync_fantasycalc
        from app.models.player_value_history import PlayerValueHistory
        monkeypatch.setattr(clients, 'fetch_fantasycalc_values', lambda: [
            {'value': 11572, 'overallRank': 1, 'positionRank': 1,
             'player': {'sleeperId': '9221', 'position': 'RB'}},
            {'value': 5000, 'overallRank': 40, 'positionRank': None,
             'player': {'sleeperId': None, 'position': 'PICK'}},
        ])
        assert sync_fantasycalc() == {'fantasycalc_players': 1}
        row = PlayerValueHistory.query.filter_by(source='fantasycalc').one()
        assert (row.sleeper_id, row.value, row.overall_rank) == (9221, 11572, 1)

    def test_fantasycalc_runs_even_when_ktc_fails(self, db, monkeypatch):
        from app.logic.player_values import clients, sync
        from app.models.player_value_history import PlayerValueHistory

        def boom(**kwargs):
            raise RuntimeError('ktc down')

        monkeypatch.setattr(sync, 'sync_ktc', boom)
        monkeypatch.setattr(clients, 'fetch_fantasycalc_values', lambda: [
            {'value': 100, 'overallRank': 1, 'positionRank': 1,
             'player': {'sleeperId': '9221', 'position': 'RB'}},
        ])
        with pytest.raises(RuntimeError, match='ktc down'):
            sync.sync_player_values()
        assert PlayerValueHistory.query.filter_by(source='fantasycalc').count() == 1


# ── Endpoint ───────────────────────────────────────────────────────────────

class TestValueHistoryEndpoint:
    def _seed(self, db):
        from app.logic.player_values.upsert import upsert_values
        make_team(db, 1, 1, 'Sharks')
        make_team(db, 2, 2, 'Jets')
        player = make_player(db, 101, 101, 'Matthew', 'Golden', 'WR')
        player.birth_date = '2003-09-10'
        player.team_id = 2
        make_transaction(db, 1, txn_type='trade', created_at=datetime(2026, 10, 6, 15))
        make_player_move(db, 1, 101, 2, 'add')
        make_player_move(db, 1, 101, 1, 'drop')
        make_transaction(db, 2, txn_type='waiver', created_at=datetime(2026, 10, 9))
        make_player_move(db, 2, 101, 2, 'add')
        db.session.commit()
        upsert_values([
            {'source': 'ktc', 'sleeper_id': 101, 'date': date(2026, 11, 27), 'value': 5831,
             'overall_rank': 34, 'positional_rank': 15},
            {'source': 'ktc', 'sleeper_id': 101, 'date': date(2026, 5, 27), 'value': 3488,
             'overall_rank': 112, 'positional_rank': 41},
        ])

    def test_returns_points_current_and_trades(self, client, db):
        self._seed(db)
        r = client.get('/v1/players/101/value-history')
        assert r.status_code == 200
        body = r.get_json()
        assert body['success'] is True
        assert [p['d'] for p in body['points']] == ['2026-05-27', '2026-11-27']
        assert body['points'][0] == {'d': '2026-05-27', 'v': 3488, 'pr': 41, 'or': 112}
        assert body['current'] == {'value': 5831, 'positional_rank': 15, 'overall_rank': 34, 'as_of': '2026-11-27'}
        assert body['trades'] == [{'transaction_id': 1, 'date': '2026-10-06', 'from_team': 'Sharks', 'to_team': 'Jets'}]
        assert body['player']['league_team'] == 'Jets'
        assert body['attribution']['name'] == 'KeepTradeCut'

    def test_player_without_values_returns_empty_points(self, client, db):
        make_player(db, 105, 105, 'No', 'Values', 'TE')
        db.session.commit()
        body = client.get('/v1/players/105/value-history').get_json()
        assert body['points'] == [] and body['current'] is None

    def test_unknown_player_404(self, client, db):
        assert client.get('/v1/players/999999/value-history').status_code == 404

    def test_invalid_source_400(self, client, db):
        assert client.get('/v1/players/101/value-history?source=nope').status_code == 400

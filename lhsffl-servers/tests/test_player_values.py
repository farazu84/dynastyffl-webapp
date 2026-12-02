import os
from datetime import date, datetime

import pytest

from tests.conftest import make_player

FIXTURES = os.path.join(os.path.dirname(__file__), 'fixtures', 'ktc')

FANTASYCALC_RESPONSE = [
    {'value': 11572, 'overallRank': 1, 'positionRank': 1,
     'player': {'sleeperId': '101', 'position': 'WR'}},
    {'value': 5000, 'overallRank': 40, 'positionRank': None,
     'player': {'sleeperId': None, 'position': 'PICK'}},
]


def _fixture(name):
    with open(os.path.join(FIXTURES, name)) as f:
        return f.read()


class FakeKtcClient:
    """Serves the saved rankings page as page 0, empty pages after, and the saved player
    page for any slug."""

    def __init__(self):
        self.player_page_calls = []

    def rankings_page(self, page):
        return _fixture('rankings_page.html') if page == 0 else '<html></html>'

    def player_page(self, slug):
        self.player_page_calls.append(slug)
        return _fixture('player_page.html')


@pytest.fixture
def ktc_players(db, monkeypatch):
    """Chase (101) matches via DynastyProcess; Golden (102) only via birthday."""
    make_player(db, 101, 101, "Ja'Marr", 'Chase', 'WR')
    golden = make_player(db, 102, 102, 'Matthew', 'Golden', 'WR')
    golden.birth_date = '2000-03-01'
    db.session.commit()
    from app.logic.player_values import clients
    monkeypatch.setattr(clients, 'fetch_dynastyprocess_ktc_map', lambda: {1004: 101})


@pytest.fixture
def fantasycalc_api(monkeypatch):
    """Fakes the FantasyCalc HTTP call, so the real request/parse code still runs."""
    from app.logic.player_values import clients

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return FANTASYCALC_RESPONSE

    calls = []
    monkeypatch.setattr(clients.requests, 'get', lambda url, **kw: calls.append(url) or Resp())
    return calls


def test_ktc_scraper_reads_rankings_and_history():
    from app.logic.player_values.ktc_parse import (
        parse_rankings_page, parse_player_history, parse_player_birthday,
    )
    rows = parse_rankings_page(_fixture('rankings_page.html'))
    assert [r['ktc_player_id'] for r in rows] == [1004, 1871]
    assert rows[1] == {
        'ktc_player_id': 1871, 'slug': 'matthew-golden-1871', 'name': 'Matthew Golden',
        'position': 'WR', 'overall_rank': 34, 'positional_rank': 15, 'value': 5831,
    }

    history = parse_player_history(_fixture('player_page.html'))
    assert history[0] == {'date': date(2021, 3, 18), 'value': 7353, 'overall_rank': 20, 'positional_rank': 10}
    assert history[-1]['date'] == date(2026, 11, 27)
    assert parse_player_birthday(_fixture('player_page.html')) == date(2000, 3, 1)


def test_fantasycalc_values_are_fetched(fantasycalc_api):
    from app.logic.player_values.clients import fetch_fantasycalc_values, FANTASYCALC_VALUES_URL
    values = fetch_fantasycalc_values()
    assert fantasycalc_api == [FANTASYCALC_VALUES_URL]
    assert values[0]['player']['sleeperId'] == '101'
    assert values[0]['value'] == 11572


def test_ktc_sync_matches_stores_today_and_backfills(db, ktc_players):
    from app.logic.player_values.sync import sync_ktc
    from app.models.ktc_players import KtcPlayers
    from app.models.player_value_history import PlayerValueHistory

    result = sync_ktc(client=FakeKtcClient())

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
    if today.date != date(2026, 11, 27):  # the saved history already covers that day
        assert (today.value, today.overall_rank, today.positional_rank) == (5831, 34, 15)


def test_values_from_both_sources_are_stored(db, ktc_players, fantasycalc_api):
    from app.logic.player_values.sync import sync_player_values
    from app.models.player_value_history import PlayerValueHistory

    sync_player_values(ktc_kwargs={'client': FakeKtcClient()})

    fc = PlayerValueHistory.query.filter_by(source='fantasycalc').one()   # the pick is skipped
    assert (fc.sleeper_id, fc.date, fc.value, fc.overall_rank) == (101, datetime.utcnow().date(), 11572, 1)
    assert PlayerValueHistory.query.filter_by(source='ktc', sleeper_id=101).count() > 0
    assert PlayerValueHistory.query.filter_by(source='ktc', sleeper_id=102).count() > 0

    before = PlayerValueHistory.query.count()
    sync_player_values(ktc_kwargs={'client': FakeKtcClient()})
    assert PlayerValueHistory.query.count() == before

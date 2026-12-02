import io
from datetime import date
from unittest.mock import patch

import pytest

from tests.conftest import make_player, make_league_state

M = 1_000_000
NOV_2026 = date(2026, 11, 28)


def _season(year, team, base, prorated, guaranteed, cap, cash, option=0.0, workout=0.0, per_game=0.0):
    return {'year': str(year), 'team': team, 'base_salary': base, 'prorated_bonus': prorated,
            'option_bonus': option, 'roster_bonus': None, 'guaranteed_salary': guaranteed,
            'cap_number': cap, 'cap_percent': None, 'cash_paid': cash, 'workout_bonus': workout,
            'per_game_roster_bonus': per_game, 'other_bonus': None}


def _deal(team, ctype, status, year, yrs, total, apy, guarantees, earned=0.0, pct=0.0):
    return {'team': team, 'contract_type': ctype, 'status': status, 'year_signed': year, 'yrs': yrs,
            'total': total, 'apy': apy, 'guarantees': guarantees, 'amount_earned': earned,
            'percent_earned': pct, 'effective_apy': apy}


# Justin Jefferson's real OTC data: 2024 extension, one option bonus (first prorated in
# 2025), 2029 void year. OTC's own page: 2027 cut = $65,150,950 dead / -$15,707,100;
# 2028 cut = $31,450,100 dead / +$21,993,750.
JEFFERSON_SEASONS = [
    _season(2020, 'Vikings', 0.61, 1.775965, 0.61, 2.385965, 7.71386),
    _season(2024, 'Vikings', 1.125, 7.4876, 1.125, 8.6126, 38.063),
    _season(2025, 'Vikings', 1.17, 7.4876, 1.17, 15.1676, 31.68, option=6.0, workout=0.25, per_game=0.51),
    _season(2026, 'Vikings', 1.215, 13.44385, 1.975, 21.16885, 25.75, option=6.0, per_game=0.51),
    _season(2027, 'Vikings', 29.24, 13.44385, 14.257, 49.44385, 30.0, option=6.0, workout=0.25, per_game=0.51),
    _season(2028, 'Vikings', 33.24, 13.44385, 0.0, 53.44385, 34.0, option=6.0, workout=0.25, per_game=0.51),
    _season(2029, 'Vikings', 99.0, 6.00625, 0.0, 12.00625, 0.0, option=6.0),
    _season(2030, 'Vikings', 40.0, 0.0, 0.0, 0.0, 0.0),  # placeholder only: dropped
    {**_season(0, 'Total', 171.0, 68.4, 24.5, 172.9, 172.6), 'year': 'Total'},
]
JEFFERSON_HISTORY = [
    _deal('Vikings', 'Drafted', 'Extended', 2020, 4, 13.122806, 3.280702, 13.122806, 13.122806, 1.0),
    _deal('Vikings', 'Extension', 'Active', 2024, 4, 140.0, 35.0, 88.743, 69.743, 0.498),
]

KICKER_SEASONS = [_season(2026, 'Chiefs', 1.0, 0.0, 0.0, 1.0, 1.0)]
KICKER_HISTORY = [_deal('Chiefs', 'SFA', 'Active', 2026, 1, 1.0, 1.0, 0.0)]


def _row(otc_id, gsis_id, position, year_signed, apy, apy_cap_pct, seasons, history):
    return {'player': f'player {otc_id}', 'position': position, 'is_active': True,
            'year_signed': year_signed, 'apy': apy, 'apy_cap_pct': apy_cap_pct, 'otc_id': otc_id,
            'gsis_id': gsis_id, 'player_page': f'https://overthecap.com/player/x/{otc_id}/',
            'season_history': seasons, 'contract_history': history}


def _parquet(rows):
    import pyarrow as pa
    import pyarrow.parquet as pq
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows), buf)
    return buf.getvalue()


def _file():
    return _parquet([
        # Both of Jefferson's contract rows carry the same histories, as in the real file.
        _row(8762, 'GS-JJ', 'WR', 2020, 3.280702, 0.017, JEFFERSON_SEASONS, JEFFERSON_HISTORY),
        _row(8762, 'GS-JJ', 'WR', 2024, 35.0, 0.137, JEFFERSON_SEASONS, JEFFERSON_HISTORY),
        _row(500, 'GS-K', 'K', 2026, 1.0, 0.004, KICKER_SEASONS, KICKER_HISTORY),
        _row(600, 'GS-LB', 'LB', 2026, 1.0, 0.004, KICKER_SEASONS, KICKER_HISTORY),  # not a position we keep
        _row(700, None, 'TE', 2026, 1.0, 0.004, KICKER_SEASONS, KICKER_HISTORY),     # no gsis_id
    ])


@pytest.fixture
def players(db):
    for pid, sid, first, last, pos, gsis in [(1, 101, 'Justin', 'Jefferson', 'WR', 'GS-JJ'),
                                             (2, 102, 'Kicker', 'Guy', 'K', 'GS-K'),
                                             (3, 103, 'No', 'Contract', 'TE', 'GS-NONE')]:
        make_player(db, pid, sid, first, last, pos).gsis_id = gsis
    db.session.commit()


def _sync(data=None):
    """Sync with no DynastyProcess / nflverse ids: players match on their Sleeper gsis_id."""
    from app.logic.contracts.sync import sync_contracts
    return sync_contracts(data if data is not None else _file(), id_sources=({}, {}))


def test_sync_stores_matched_players(db, players):
    from app.models.player_contracts import PlayerContracts, PlayerContractYears
    result = _sync()
    assert result == {'otc_players': 2, 'matched_players': 2, 'match_methods': {'sleeper': 2},
                      'unmatched_active': 1, 'contracts': 3, 'seasons': 8, 'file_timestamp': None}

    deals = PlayerContracts.query.filter_by(sleeper_id=101).order_by(PlayerContracts.seq).all()
    assert [(d.contract_type, d.status, d.year_signed) for d in deals] == [
        ('Drafted', 'Extended', 2020), ('Extension', 'Active', 2024)]
    assert deals[1].total_value == 140 * M and deals[1].apy_cap_pct == pytest.approx(0.137)
    seasons = PlayerContractYears.query.filter_by(sleeper_id=101).order_by(PlayerContractYears.season)
    assert [y.season for y in seasons] == [2020, 2024, 2025, 2026, 2027, 2028, 2029]  # no Total, no 2030


def test_sync_keeps_existing_data_when_nothing_matches(db, players):
    from app.models.player_contracts import PlayerContracts
    _sync()
    with pytest.raises(RuntimeError):
        _sync(_parquet([_row(1, 'GS-OTHER', 'WR', 2026, 1.0, 0.0, KICKER_SEASONS, KICKER_HISTORY)]))
    assert PlayerContracts.query.count() == 3


class _Nov2026(date):
    @classmethod
    def today(cls):
        return NOV_2026


def test_profile_returns_contract(client, db, players):
    make_league_state(db)
    db.session.commit()
    _sync()
    with patch('app.logic.contracts.summary.date', _Nov2026):
        contract = client.get('/v1/players/101/profile').get_json()['contract']
        missing = client.get('/v1/players/103/profile').get_json()['contract']

    cur = contract['current']
    assert (cur['type'], cur['year_signed'], cur['apy']) == ('Extension', 2024, 35 * M)
    assert cur['estimates_reliable'] is True
    assert (cur['seasons_left'], cur['free_agent_year'], cur['void_years']) == (3, 2029, 1)
    assert cur['next_out'] == {'season': 2028, 'dead_money': 31_450_100, 'cap_savings': 21_993_750}

    by_season = {y['season']: y for y in contract['seasons']}
    assert (by_season[2027]['dead_money'], by_season[2027]['cap_savings']) == (65_150_950, -15_707_100)
    assert by_season[2029]['is_void']
    assert [h['year_signed'] for h in contract['history']] == [2024, 2020]   # newest first
    assert contract['source']['url'] == 'https://overthecap.com/player/x/8762/'
    assert missing is None

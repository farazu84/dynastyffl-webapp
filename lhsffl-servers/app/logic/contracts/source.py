"""Download and parse nflverse's `historical_contracts.parquet` (Over The Cap data).

The file has one row per contract, but each player's `season_history` (cap and cash by
season, whole career) and `contract_history` (every deal signed) are repeated on all of
his rows, so one row per player is kept. Money is in millions of dollars as floats;
everything returned here is whole dollars.
"""
import io
import logging
from collections import Counter

import requests

from app.models.player_contracts import CONTRACT_TYPES, CONTRACT_STATUSES

logger = logging.getLogger(__name__)

RELEASE_URL = 'https://github.com/nflverse/nflverse-data/releases/download/contracts/'
CONTRACTS_URL = RELEASE_URL + 'historical_contracts.parquet'
TIMESTAMP_URL = RELEASE_URL + 'timestamp.txt'
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; lhsffl-sync/1.0)'}
TIMEOUT_SECONDS = 120

POSITIONS = ('QB', 'RB', 'WR', 'TE', 'K')
# A bad value outside this range is stored as NULL rather than failing the insert.
MAX_DOLLARS = 5_000_000_000

_COLUMNS = ['player', 'position', 'is_active', 'year_signed', 'apy', 'apy_cap_pct', 'otc_id',
            'gsis_id', 'player_page', 'season_history', 'contract_history']
_SEASON_MONEY = ('base_salary', 'prorated_bonus', 'option_bonus', 'roster_bonus', 'workout_bonus',
                 'per_game_roster_bonus', 'other_bonus', 'guaranteed_salary', 'cap_number', 'cash_paid')


def download():
    resp = requests.get(CONTRACTS_URL, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.content


def file_timestamp():
    """When nflverse last rebuilt the file, e.g. '2026-11-28 05:38:48 EST'. Best effort."""
    try:
        resp = requests.get(TIMESTAMP_URL, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        return resp.text.strip()
    except Exception as e:
        logger.warning(f'Contracts timestamp unavailable: {e}')
        return None


class Problems:
    """Counts of values the sync stored as NULL, logged once per run."""

    def __init__(self):
        self.counts = Counter()

    def add(self, kind, value):
        self.counts[(kind, value)] += 1

    def log(self):
        for (kind, value), n in sorted(self.counts.items(), key=str):
            logger.warning(f'Contracts sync: {kind} {value!r} stored as NULL ({n} rows)')


def _int(value):
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _float(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _dollars(millions, problems=None):
    value = _float(millions)
    if value is None:
        return None
    dollars = int(round(value * 1_000_000))
    if abs(dollars) > MAX_DOLLARS:
        if problems:
            problems.add('out-of-range amount', value)
        return None
    return dollars


def _enum(value, allowed, kind, problems):
    if not value:
        return None
    if value in allowed:
        return value
    problems.add(kind, value)
    return None


def read_players(parquet_bytes):
    """{otc_id: row} for QB/RB/WR/TE/K, each the player's most recent contract row, with
    `contract_rows` holding every row's (year_signed, apy, apy_cap_pct). Streams the file
    in batches so peak memory stays near 180MB (a full load is about 900MB)."""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    wanted = pa.array(POSITIONS)
    players = {}
    for batch in pq.ParquetFile(io.BytesIO(parquet_bytes)).iter_batches(batch_size=1000, columns=_COLUMNS):
        batch = batch.filter(pc.is_in(batch.column('position'), value_set=wanted))
        for row in batch.to_pylist():
            otc_id = _int(row.get('otc_id'))
            if otc_id is None:
                continue
            row['otc_id'] = otc_id
            summary = (_int(row.get('year_signed')), _float(row.get('apy')), _float(row.get('apy_cap_pct')))
            current = players.get(otc_id)
            if current is None:
                row['contract_rows'] = [summary]
                players[otc_id] = row
                continue
            current['contract_rows'].append(summary)
            if (_int(row.get('year_signed')) or 0) > (_int(current.get('year_signed')) or 0):
                row['contract_rows'] = current['contract_rows']
                players[otc_id] = row
    return players


def _apy_cap_pct(entry, contract_rows):
    """contract_history entries don't carry APY as a share of the cap; the top-level row
    for the same deal (same year signed, APY within $1K) does."""
    year, apy = _int(entry.get('year_signed')), _float(entry.get('apy'))
    if apy is None:
        return None
    for row_year, row_apy, pct in contract_rows:
        if row_year == year and row_apy is not None and abs(row_apy - apy) < 0.001:
            return pct
    return None


def contract_rows(sleeper_id, row, problems):
    rows = []
    for seq, c in enumerate(row.get('contract_history') or []):
        rows.append({
            'sleeper_id': sleeper_id,
            'otc_id': row['otc_id'],
            'otc_url': row.get('player_page') or None,
            'seq': seq,
            'team': c.get('team') or None,
            'contract_type': _enum(c.get('contract_type'), CONTRACT_TYPES, 'unknown contract type', problems),
            'status': _enum(c.get('status'), CONTRACT_STATUSES, 'unknown contract status', problems),
            'year_signed': _int(c.get('year_signed')) or None,  # 0 appears on bad rows
            'years': _int(c.get('yrs')),
            'total_value': _dollars(c.get('total'), problems),
            'apy': _dollars(c.get('apy'), problems),
            'apy_cap_pct': _apy_cap_pct(c, row['contract_rows']),
            'guaranteed': _dollars(c.get('guarantees'), problems),
            'amount_earned': _dollars(c.get('amount_earned'), problems),
            'percent_earned': _float(c.get('percent_earned')),
        })
    return rows


def _active_team(row):
    active = [c for c in row.get('contract_history') or [] if c.get('status') == 'Active']
    return (active[-1].get('team') or None) if active else None


def season_rows(sleeper_id, row, problems):
    """One row per season. A player cut, traded or re-signed during a year can have an
    entry for each team that year (e.g. dead money with the old team, salary with the
    new one); the table allows one per season, so keep the current contract's team's
    entry, else the last one listed."""
    by_season = {}
    active_team = _active_team(row)
    for s in row.get('season_history') or []:
        season = _int(s.get('year'))  # None for the 'Total' row
        if season is None:
            continue
        item = {'sleeper_id': sleeper_id, 'season': season, 'team': s.get('team') or None,
                'cap_percent': _float(s.get('cap_percent'))}
        item.update({k: _dollars(s.get(k), problems) for k in _SEASON_MONEY})
        # Some seasons carry only a placeholder salary: no cap hit, cash or bonus proration.
        # Void years with a $0 cap hit but proration are kept: that money still
        # accelerates if the player is released.
        if not any(item[k] for k in ('cap_number', 'cash_paid', 'prorated_bonus', 'option_bonus')):
            continue
        kept = by_season.get(season)
        if kept is not None:
            logger.info(f"Contracts sync: {row.get('player')} ({sleeper_id}) has {season} entries for "
                        f"{kept['team']} and {item['team']}; keeping one")
            if kept['team'] == active_team and item['team'] != active_team:
                continue
        by_season[season] = item
    return [by_season[season] for season in sorted(by_season)]

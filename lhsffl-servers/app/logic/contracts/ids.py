"""Find each of our players' NFL player id (gsis_id), which the contracts file is keyed by.

Sleeper's own gsis_id can't be relied on: it's missing for almost every player with
under four NFL seasons, and some values carry a leading space. Checked 2026-11-28 on the
764 QB/RB/WR/TE/K on NFL rosters: Sleeper alone matched 146; the order below matches 733.

1. DynastyProcess's ID file (sleeper_id -> gsis_id). When it disagrees with Sleeper, it
   was the id Over The Cap had in 203 of 203 cases, so it goes first.
2. Sleeper's gsis_id, with whitespace trimmed.
3. Exact name + birth date against nflverse's player list, only when exactly one player
   fits (mostly recent rookies DynastyProcess hasn't added yet).
"""
import io
import logging
from collections import defaultdict

import requests

from app.logic.player_values import clients
from app.logic.player_values.ktc_parse import parse_date
from app.logic.player_values.matching import normalize_name

logger = logging.getLogger(__name__)

NFLVERSE_PLAYERS_URL = 'https://github.com/nflverse/nflverse-data/releases/download/players/players.parquet'


def fetch_nflverse_players():
    """[(display_name, birth_date 'YYYY-MM-DD', gsis_id)] from nflverse's player list."""
    import pyarrow.parquet as pq
    resp = requests.get(NFLVERSE_PLAYERS_URL, headers=clients.HEADERS, timeout=120)
    resp.raise_for_status()
    table = pq.read_table(io.BytesIO(resp.content), columns=['display_name', 'birth_date', 'gsis_id'])
    return [(r['display_name'], r['birth_date'], r['gsis_id']) for r in table.to_pylist()]


def name_birthdate_index(nflverse_players):
    """{(normalized name, date): {gsis_id}}"""
    index = defaultdict(set)
    for name, born, gsis in nflverse_players:
        born = parse_date(str(born)) if born else None
        if name and born and gsis:
            index[(normalize_name(name), born)].add(gsis.strip())
    return index


def load_sources():
    """(dynastyprocess map, name+birthdate index). A source that fails to download is
    logged and left empty; the sync's match-count gate stops a bad run from replacing data."""
    try:
        dp_map = clients.fetch_dynastyprocess_gsis_map()
    except Exception as e:
        logger.warning(f'Contracts sync: DynastyProcess ID file unavailable: {e}')
        dp_map = {}
    try:
        index = name_birthdate_index(fetch_nflverse_players())
    except Exception as e:
        logger.warning(f'Contracts sync: nflverse player list unavailable: {e}')
        index = {}
    return dp_map, index


def resolve(player, dp_map, index):
    """(gsis_id, method) for one Players row, or (None, None)."""
    gsis = dp_map.get(player.sleeper_id)
    if gsis:
        return gsis, 'dynastyprocess'
    gsis = (player.gsis_id or '').strip()
    if gsis:
        return gsis, 'sleeper'
    born = parse_date(player.birth_date) if player.birth_date else None
    if born:
        found = index.get((normalize_name(f'{player.first_name or ""} {player.last_name or ""}'), born), ())
        if len(found) == 1:
            return next(iter(found)), 'name+birthdate'
    return None, None

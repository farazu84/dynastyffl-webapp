"""Daily contracts sync: replace stored contracts with the latest Over The Cap data for
our QB/RB/WR/TE/K players, matched by gsis_id (the NFL's player id; see ids.py for how
each of our players' id is found)."""
import logging
from collections import Counter, defaultdict

from app import db
from app.models.players import Players
from app.models.player_contracts import PlayerContracts, PlayerContractYears
from app.logic.contracts import ids, source

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1000
# Refuse to replace the data if far fewer players match than are stored now.
MIN_MATCH_SHARE = 0.5


def _latest_by_gsis(players):
    """{gsis_id: row}. A few people have two OTC ids; keep the one with the latest contract."""
    by_gsis = {}
    for row in players.values():
        gsis = (row.get('gsis_id') or '').strip()  # ids.resolve strips ours too
        if not gsis:
            continue
        current = by_gsis.get(gsis)
        if current is not None:
            logger.info(f"Contracts sync: gsis {gsis} has OTC ids {current['otc_id']} and {row['otc_id']}")
        if current is None or (row.get('year_signed') or 0) > (current.get('year_signed') or 0):
            by_gsis[gsis] = row
    return by_gsis


def _insert(table, rows):
    for i in range(0, len(rows), CHUNK_SIZE):
        db.session.execute(table.insert(), rows[i:i + CHUNK_SIZE])


def sync_contracts(parquet_bytes=None, id_sources=None):
    """Download, match and replace both contract tables in one transaction.

    id_sources: (dynastyprocess map, name+birthdate index) for tests; downloaded otherwise.
    Raises (writing nothing, keeping the current data) when the file has no players, no
    player matches, or under half as many players match as are stored now.
    """
    timestamp = None
    if parquet_bytes is None:
        timestamp = source.file_timestamp()
        parquet_bytes = source.download()

    players = source.read_players(parquet_bytes)
    if not players:
        raise RuntimeError('Contracts file had no QB/RB/WR/TE/K players; its format may have changed')
    by_gsis = _latest_by_gsis(players)

    dp_map, index = id_sources if id_sources is not None else ids.load_sources()
    ours = defaultdict(list)
    methods = Counter()
    for player in Players.query.filter(Players.position.in_(source.POSITIONS)).all():
        gsis, method = ids.resolve(player, dp_map, index)
        if gsis and gsis in by_gsis:
            ours[gsis].append(player.sleeper_id)
            methods[method] += 1

    problems = source.Problems()
    contracts, seasons, matched = [], [], 0
    for gsis, sleeper_ids in ours.items():
        row = by_gsis[gsis]
        if len(sleeper_ids) > 1:
            logger.warning(f'Contracts sync: gsis {gsis} matched several of our players {sleeper_ids}')
        for sleeper_id in sleeper_ids:
            matched += 1
            contracts += source.contract_rows(sleeper_id, row, problems)
            seasons += source.season_rows(sleeper_id, row, problems)

    stored = db.session.query(PlayerContracts.sleeper_id).distinct().count()
    if not matched:
        raise RuntimeError('No contracts matched our players by gsis_id; keeping the existing data')
    if stored and matched < stored * MIN_MATCH_SHARE:
        raise RuntimeError(f'Only {matched} players matched (stored: {stored}); '
                           'the file may be partial, keeping the existing data')

    active_otc = {row['otc_id'] for row in players.values() if row.get('is_active')}
    matched_otc = {by_gsis[g]['otc_id'] for g in ours if g in by_gsis}
    unmatched_active = len(active_otc - matched_otc)
    no_gsis = sorted(row.get('player') or str(row['otc_id']) for row in players.values()
                     if row.get('is_active') and not row.get('gsis_id'))
    if no_gsis:
        logger.warning(f'Contracts sync: active players with no gsis_id ({len(no_gsis)}): ' + '; '.join(no_gsis))
    problems.log()

    try:
        PlayerContracts.query.delete()
        PlayerContractYears.query.delete()
        _insert(PlayerContracts.__table__, contracts)
        _insert(PlayerContractYears.__table__, seasons)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    result = {'otc_players': len(by_gsis), 'matched_players': matched, 'match_methods': dict(methods),
              'unmatched_active': unmatched_active, 'contracts': len(contracts), 'seasons': len(seasons),
              'file_timestamp': timestamp}
    logger.info(f'Contracts sync: {result}')
    return result

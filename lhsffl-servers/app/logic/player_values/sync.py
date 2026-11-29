import logging
from datetime import datetime

from app import db
from app.models.ktc_players import KtcPlayers
from app.models.players import Players
from app.logic.player_values import clients
from app.logic.player_values.ktc_parse import (
    parse_rankings_page, parse_player_history, parse_player_birthday,
)
from app.logic.player_values.matching import PlayerIndex, match_by_ids, match_fallback
from app.models.player_value_history import PlayerValueHistory
from app.logic.player_values.upsert import upsert_values

logger = logging.getLogger(__name__)

# Daily caps on the expensive (~1.8MB) KTC player-page fetches, so the nightly run stays short.
DAILY_BACKFILL_LIMIT = 25
DAILY_BIRTHDAY_LOOKUP_LIMIT = 25

OFFENSE_POSITIONS = {'QB', 'RB', 'WR', 'TE'}


def _today():
    return datetime.utcnow().date()


def fetch_ktc_rankings(client):
    """Read rankings pages 0, 1, 2... until a page has no new players."""
    rows, seen = [], set()
    for page in range(clients.KTC_MAX_RANKINGS_PAGES):
        page_rows = [r for r in parse_rankings_page(client.rankings_page(page))
                     if r['ktc_player_id'] not in seen]
        if not page_rows:
            break
        for r in page_rows:
            seen.add(r['ktc_player_id'])
        rows.extend(page_rows)
    return rows


def _history_rows(sleeper_id, points):
    return [{
        'source': 'ktc',
        'sleeper_id': sleeper_id,
        'date': p['date'],
        'value': p['value'],
        'overall_rank': p['overall_rank'],
        'positional_rank': p['positional_rank'],
    } for p in points]


def _fetch_player_page(client, kp):
    """Fetch a KTC player page and record the attempt, so players whose page keeps failing
    or has no birthday go to the back of the queue instead of using up each day's limit."""
    kp.page_fetched_at = datetime.utcnow()
    return client.player_page(kp.slug)


def _queue_order(kp):
    """Never-fetched players first, then the longest since their last fetch."""
    return (kp.page_fetched_at is not None, kp.page_fetched_at or datetime.min)


def _store_history(kp, html):
    """Parse a player page and store its full history. Returns the number of rows."""
    count = upsert_values(_history_rows(kp.sleeper_id, parse_player_history(html)))
    kp.history_backfilled_at = datetime.utcnow()
    db.session.commit()
    return count


FALLBACK_METHODS = ('birthdate', 'name')


def _release(sleeper_id):
    """A wrong match wrote KTC rows (backfilled history and/or daily values) under
    sleeper_id: delete them, and queue whichever KTC player rightly holds that id for a
    fresh backfill."""
    PlayerValueHistory.query.filter_by(source='ktc', sleeper_id=sleeper_id).delete()
    for holder in KtcPlayers.query.filter_by(sleeper_id=sleeper_id).all():
        holder.history_backfilled_at = None


def _set_match(kp, sleeper_id, method):
    if kp.sleeper_id != sleeper_id:
        if kp.sleeper_id is not None:
            old = kp.sleeper_id
            kp.sleeper_id = None
            db.session.flush()
            _release(old)
        # A new (or changed) match needs its history fetched for the new sleeper_id.
        kp.history_backfilled_at = None
    kp.sleeper_id = sleeper_id
    kp.match_method = method if sleeper_id else None


def sync_ktc(client=None, backfill_limit=DAILY_BACKFILL_LIMIT,
             birthday_limit=DAILY_BIRTHDAY_LOOKUP_LIMIT):
    """Refresh KTC players, match them, store today's values and backfill pending history.

    A limit of None means no limit (used by the one-time backfill).
    """
    client = client or clients.KtcClient()
    today = _today()

    rankings = fetch_ktc_rankings(client)
    if not rankings:
        raise RuntimeError('KTC rankings returned no players; the page layout may have changed')

    try:
        dp_map = clients.fetch_dynastyprocess_ktc_map()
    except Exception as e:  # matching falls back to overrides + birthdays
        logger.warning(f'DynastyProcess ID file unavailable: {e}')
        dp_map = {}

    # 1. Upsert KtcPlayers and run the ID-based matching steps.
    existing = {kp.ktc_player_id: kp for kp in KtcPlayers.query.all()}
    by_id = {}
    for row in rankings:
        kp = existing.get(row['ktc_player_id'])
        if kp is None:
            kp = KtcPlayers(ktc_player_id=row['ktc_player_id'])
            db.session.add(kp)
        kp.slug, kp.name, kp.position, kp.last_seen = row['slug'], row['name'], row['position'], today
        sleeper_id, method = match_by_ids(kp.ktc_player_id, dp_map)
        if sleeper_id:
            _set_match(kp, sleeper_id, method)
        by_id[kp.ktc_player_id] = kp
    db.session.commit()

    # 2. Fallback matching (birthday / name) for players the ID steps didn't match. Earlier
    #    fallback matches are re-checked every run so a bad one gets corrected. The birthday
    #    lives on the player page, which is fetched once; if that page leads to a match its
    #    history is stored right away.
    to_check = [kp for kp in by_id.values()
                if kp.sleeper_id is None or kp.match_method in FALLBACK_METHODS]
    to_check.sort(key=_queue_order)
    birthday_lookups = 0
    if to_check:
        index = PlayerIndex(Players.query.filter(Players.position.in_(OFFENSE_POSITIONS)).all())
        claimed = {sid for (sid,) in db.session.query(KtcPlayers.sleeper_id)
                   .filter(KtcPlayers.sleeper_id.isnot(None),
                           ~KtcPlayers.match_method.in_(FALLBACK_METHODS)).all()}
        for kp in to_check:
            html = None
            if kp.birthday is None and kp.sleeper_id is None:
                if birthday_limit is None or birthday_lookups < birthday_limit:
                    birthday_lookups += 1
                    try:
                        html = _fetch_player_page(client, kp)
                        kp.birthday = parse_player_birthday(html)
                    except Exception as e:
                        logger.warning(f'KTC page fetch failed for {kp.slug}: {e}')
            sleeper_id, method = match_fallback(kp.name, kp.position, kp.birthday, index, claimed)
            if sleeper_id != kp.sleeper_id or method != kp.match_method:
                if kp.sleeper_id is not None:
                    logger.warning(f'KTC match for {kp.name} changed: sleeper {kp.sleeper_id} -> {sleeper_id}')
                _set_match(kp, sleeper_id, method)
            if sleeper_id:
                claimed.add(sleeper_id)
                if html and kp.history_backfilled_at is None:
                    try:
                        _store_history(kp, html)
                    except Exception as e:
                        logger.warning(f'KTC history parse failed for {kp.slug}: {e}')
        db.session.commit()

    still_unmatched = sorted(
        f"{kp.name} ({kp.position}, ktc_id {kp.ktc_player_id})"
        for kp in by_id.values() if kp.sleeper_id is None)
    if still_unmatched:
        logger.warning(f'KTC players without a Sleeper match ({len(still_unmatched)}): '
                       + '; '.join(still_unmatched))

    # 3. Today's value for every matched player.
    today_rows = [{
        'source': 'ktc',
        'sleeper_id': by_id[r['ktc_player_id']].sleeper_id,
        'date': today,
        'value': r['value'],
        'overall_rank': r['overall_rank'],
        'positional_rank': r['positional_rank'],
    } for r in rankings if by_id[r['ktc_player_id']].sleeper_id]
    upsert_values(today_rows)

    # 4. Backfill full history for matched players that don't have it yet.
    pending_query = (KtcPlayers.query
                     .filter(KtcPlayers.sleeper_id.isnot(None),
                             KtcPlayers.history_backfilled_at.is_(None))
                     # NULLs sort first in MySQL and SQLite, so never-fetched players lead
                     # and players whose fetch keeps failing rotate to the back.
                     .order_by(KtcPlayers.page_fetched_at, KtcPlayers.last_seen.desc(),
                               KtcPlayers.ktc_player_id))
    pending = pending_query.all() if backfill_limit is None else pending_query.limit(backfill_limit).all()
    backfilled, failed = 0, []
    for kp in pending:
        try:
            _store_history(kp, _fetch_player_page(client, kp))
            backfilled += 1
        except Exception as e:
            db.session.rollback()
            kp.page_fetched_at = datetime.utcnow()
            db.session.commit()
            failed.append(kp.slug)
            logger.warning(f'KTC history backfill failed for {kp.slug}: {e}')

    return {
        'ranked_players': len(rankings),
        'matched': len(today_rows),
        'unmatched': still_unmatched,
        'birthday_lookups': birthday_lookups,
        'histories_backfilled': backfilled,
        'histories_failed': failed,
        'histories_pending': pending_query.count(),
    }


def sync_fantasycalc():
    """Store today's FantasyCalc 1QB values. Collected only; not shown on the site yet."""
    today = _today()
    rows = []
    for item in clients.fetch_fantasycalc_values():
        player = item.get('player') or {}
        sleeper_id = str(player.get('sleeperId') or '')
        if player.get('position') not in OFFENSE_POSITIONS or not sleeper_id.isdigit():
            continue
        rows.append({
            'source': 'fantasycalc',
            'sleeper_id': int(sleeper_id),
            'date': today,
            'value': int(item.get('value') or 0),
            'overall_rank': item.get('overallRank'),
            'positional_rank': item.get('positionRank'),
        })
    upsert_values(rows)
    return {'fantasycalc_players': len(rows)}


def sync_player_values(ktc_kwargs=None):
    """Daily step in SyncService.full_sync. Runs KTC then FantasyCalc. One failing never stops the other; any failure raises
    at the end so the sync is recorded as failed."""
    result, errors = {}, []
    for name, fn, kwargs in (('ktc', sync_ktc, ktc_kwargs or {}),
                             ('fantasycalc', sync_fantasycalc, {})):
        try:
            result[name] = fn(**kwargs)
        except Exception as e:
            db.session.rollback()
            logger.exception(f'{name} value sync failed')
            errors.append(f'{name}: {e}')
    if errors:
        raise RuntimeError('; '.join(errors))
    return result


def backfill_ktc_history():
    """The 'ktc' backfill dataset: everything sync_player_values does, with no per-run
    limits, so every pending player's history is backfilled."""
    return sync_player_values(ktc_kwargs={'backfill_limit': None, 'birthday_limit': None})

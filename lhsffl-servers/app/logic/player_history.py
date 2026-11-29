from datetime import date, datetime, timedelta

from app.models.draft_picks import DraftPicks
from app.models.players import Players
from app.logic.transaction_queries import get_trade_tree


def ordinal(n):
    if 10 <= n % 100 <= 20:
        return f'{n}th'
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def pick_slot(round_, slot):
    return f'{round_}.{slot:02d}'


def _player_name(p):
    return f'{p.first_name} {p.last_name}' if p else None


def draft_entries(sleeper_id, team_info):
    """Startup and rookie draft picks that took this player, oldest first. (Expansion
    selections come through transactions instead.)"""
    picks = (DraftPicks.query
             .filter(DraftPicks.player_sleeper_id == sleeper_id,
                     DraftPicks.type.in_(('startup', 'rookie')))
             .order_by(DraftPicks.season)
             .all())
    entries = []
    for p in picks:
        slot = pick_slot(p.round, p.draft_slot)
        draft_name = 'Startup draft' if p.type == 'startup' else f'{p.season} rookie draft'
        entries.append({
            'type': f'{p.type}_draft',
            'season': p.season,
            'round': p.round,
            'pick': slot,
            'pick_no': p.pick_no,
            'draft': draft_name,
            'team': team_info(p.drafting_roster_id),
        })
    return entries


def _used_picks(trades):
    """{(season, round, original_roster_id): DraftPicks} for traded rookie picks already used."""
    keys = {(m['season'], m['round'], m['roster_id'])
            for t in trades for m in t['draft_pick_moves']}
    if not keys:
        return {}
    seasons = {k[0] for k in keys}
    rows = (DraftPicks.query
            .filter(DraftPicks.type == 'rookie', DraftPicks.season.in_(seasons))
            .all())
    used = {(r.season, r.round, r.original_roster_id): r for r in rows if (r.season, r.round, r.original_roster_id) in keys}
    players = {p.sleeper_id: p for p in Players.query.filter(
        Players.sleeper_id.in_([r.player_sleeper_id for r in used.values() if r.player_sleeper_id])).all()}
    return {k: (r, players.get(r.player_sleeper_id)) for k, r in used.items()}


def _pick_label(move, used):
    label = f"{move['season']} {ordinal(move['round'])}"
    hit = used.get((move['season'], move['round'], move['roster_id']))
    if hit:
        pick, player = hit
        detail = pick_slot(pick.round, pick.draft_slot)
        if player:
            detail += f' · {_player_name(player)}'
        label += f' ({detail})'
    return label


def _trade_sides(txn, sleeper_id, used, team_info):
    """One side per roster in the trade, listing what that roster received."""
    rosters = [rm['sleeper_roster_id'] for rm in txn['roster_moves']]
    for pm in txn['player_moves']:
        if pm['sleeper_roster_id'] not in rosters:
            rosters.append(pm['sleeper_roster_id'])

    received = {rid: [] for rid in rosters}
    for pm in txn['player_moves']:
        if pm['action'] != 'add':
            continue
        player = pm.get('player') or {}
        received.setdefault(pm['sleeper_roster_id'], []).append({
            'kind': 'player',
            'position': player.get('position'),
            'name': f"{player.get('first_name', '')} {player.get('last_name', '')}".strip() or f"Player {pm['player_sleeper_id']}",
            'sleeper_id': pm['player_sleeper_id'],
            'is_subject': pm['player_sleeper_id'] == sleeper_id,
        })
    for dm in txn['draft_pick_moves']:
        received.setdefault(dm['owner_id'], []).append({'kind': 'pick', 'label': _pick_label(dm, used)})
    for wb in txn['waiver_budget_moves']:
        # Sync stores the FAAB sender. In a two-team trade the other team received it;
        # with more teams the receiver is unknown, so show it on the sender as sent.
        sender = wb['sleeper_roster_id']
        others = [rid for rid in rosters if rid != sender]
        if len(others) == 1:
            received.setdefault(others[0], []).append({'kind': 'faab', 'label': f"${wb['amount']} FAAB"})
        else:
            received.setdefault(sender, []).append({'kind': 'faab', 'label': f"${wb['amount']} FAAB sent"})

    return [{'team': team_info(rid), 'received': items} for rid, items in received.items()]


def _iso_date(value):
    if not value:
        return None
    if isinstance(value, str):
        return value[:10]
    return value.date().isoformat() if isinstance(value, datetime) else str(value)


def transaction_history(sleeper_id, team_info):
    """Trades, waiver / free-agent adds and drops, and expansion moves, oldest first."""
    _, txns = get_trade_tree(sleeper_id)
    serialized = [t.serialize() for t in txns]
    trades = [t for t in serialized if t['type'] == 'trade']
    used = _used_picks(trades)

    items = []
    for t in serialized:
        mine = [pm for pm in t['player_moves'] if pm['player_sleeper_id'] == sleeper_id]
        add = next((pm for pm in mine if pm['action'] == 'add'), None)
        drop = next((pm for pm in mine if pm['action'] == 'drop'), None)
        base = {'date': _iso_date(t.get('created_at') or t.get('status_updated_at')),
                'season': t.get('year'), 'transaction_id': t['transaction_id'], 'sides': None}

        if t['type'] == 'trade':
            to_team = team_info(add['sleeper_roster_id']) if add else None
            from_team = team_info(drop['sleeper_roster_id']) if drop else None
            items.append({**base, 'type': 'trade',
                          'title': f"{(from_team or {}).get('name', 'Unknown')} → {(to_team or {}).get('name', 'Unknown')}",
                          'to_team': to_team, 'from_team': from_team,
                          'sides': _trade_sides(t, sleeper_id, used, team_info)})
            continue

        others_added = [pm for pm in t['player_moves'] if pm['action'] == 'add' and pm['player_sleeper_id'] != sleeper_id]
        if t['type'] == 'expansion':
            if add:
                team = team_info(add['sleeper_roster_id'])
                items.append({**base, 'type': 'expansion', 'title': f"Selected by {team['name']}", 'to_team': team})
            elif drop:
                team = team_info(drop['sleeper_roster_id'])
                items.append({**base, 'type': 'expansion_loss', 'title': f"Left {team['name']} in the expansion draft",
                              'to_team': None, 'from_team': team})
            continue

        # waiver / free_agent
        if drop:
            team = team_info(drop['sleeper_roster_id'])
            title = f"Dropped by {team['name']}"
            if others_added:
                player = others_added[0].get('player') or {}
                title += f" for {player.get('first_name', '')} {player.get('last_name', '')}".rstrip()
            items.append({**base, 'type': 'drop', 'title': title, 'to_team': None, 'from_team': team})
        if add:
            team = team_info(add['sleeper_roster_id'])
            verb = 'Claimed off waivers by' if t['type'] == 'waiver' else 'Signed as a free agent by'
            items.append({**base, 'type': t['type'], 'title': f"{verb} {team['name']}", 'to_team': team})
    return items


def build_history(sleeper_id, team_info):
    """Draft entries plus transactions, in date order. Drafts have no date in our data, so
    they sort at the start of their season (no rookie can move before he's drafted)."""
    drafts = [{
        'type': d['type'], 'date': None, 'season': d['season'], 'transaction_id': None,
        'title': f"Pick {d['pick']} · {d['team']['name']}", 'to_team': d['team'], 'sides': None,
    } for d in draft_entries(sleeper_id, team_info)]

    def sort_key(item):
        return item['date'] or f"{item.get('season') or 0:04d}-01-01"

    return sorted(drafts + transaction_history(sleeper_id, team_info), key=sort_key)


def _approx_week_date(year, week):
    """Rough calendar date of an NFL week (week 1 is early September)."""
    return date(year, 9, 5) + timedelta(weeks=week - 1)


def _event_date(item):
    """Calendar date of a history item; drafts (no date) count as May of their season.
    None when neither a date nor a season is on record."""
    if item['date']:
        return date.fromisoformat(item['date'])
    return date(item['season'], 5, 1) if item.get('season') else None


def attach_stint_dates(stints, history):
    """Give each team stint a start and end date (ISO), from the move that put him on the
    team and the move that took him off it. Falls back to the first/last game week's date
    when no move is on record. Current stints end with None (still there)."""
    joins, leaves = {}, {}
    for item in history:
        when = _event_date(item)
        if when is None:
            continue
        if item.get('to_team'):
            joins.setdefault(item['to_team']['roster_id'], []).append(when)
        if item.get('from_team'):
            leaves.setdefault(item['from_team']['roster_id'], []).append(when)

    # Week dates are estimates, so allow a week of slack either side.
    slack = timedelta(days=7)
    for stint in stints:
        rid = stint['team']['roster_id']
        first = _approx_week_date(stint['first']['year'], stint['first']['week'])
        last = _approx_week_date(stint['last']['year'], stint['last']['week'])
        before = [d for d in joins.get(rid, []) if d <= first + slack]
        after = [d for d in leaves.get(rid, []) if d >= last - slack]
        stint['start_date'] = max(before).isoformat() if before else first.isoformat()
        if stint['is_current']:
            stint['end_date'] = None
        else:
            stint['end_date'] = min(after).isoformat() if after else last.isoformat()
    return stints


def latest_move(history, current_team_id):
    """The newest history item that put him on his current team."""
    if not current_team_id:
        return None
    for item in reversed(history):
        to_team = item.get('to_team')
        if to_team and to_team.get('team_id') == current_team_id:
            return item
    return None

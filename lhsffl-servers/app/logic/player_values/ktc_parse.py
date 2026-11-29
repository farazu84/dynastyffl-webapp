"""Pure parsers for KeepTradeCut pages. No network or database access here."""
import json
import re
from datetime import date, datetime, timezone

from bs4 import BeautifulSoup

POSITIONS = ('QB', 'RB', 'WR', 'TE')

_SLUG_RE = re.compile(r'/dynasty-rankings/players/([a-z0-9-]+-(\d+))$')
_POS_RANK_RE = re.compile(r'^(QB|RB|WR|TE)(\d+)$')
_ONEQB_SCRIPT_RE = re.compile(r'<script[^>]*id=["\']pd-oneqb["\'][^>]*>(.*?)</script>', re.S)
_PLAYER_VAR_RE = re.compile(r'var\s+player\s*=\s*')


def parse_rankings_page(html):
    """Parse one KTC dynasty rankings page into player rows.

    Returns a list of dicts: ktc_player_id, slug, name, position, overall_rank,
    positional_rank, value. Draft-pick rows and anything malformed are skipped.
    """
    soup = BeautifulSoup(html, 'html.parser')
    rows = []
    for block in soup.select('div.onePlayer'):
        link = block.select_one('.player-name a[href]')
        rank_el = block.select_one('.rank-number p')
        pos_el = block.select_one('.position-team p.position')
        value_el = block.select_one('.value p')
        if not (link and rank_el and pos_el and value_el):
            continue

        slug_match = _SLUG_RE.search(link['href'].strip())
        pos_match = _POS_RANK_RE.match(pos_el.get_text(strip=True))
        if not (slug_match and pos_match):
            continue

        try:
            rows.append({
                'ktc_player_id': int(slug_match.group(2)),
                'slug': slug_match.group(1),
                'name': link.get_text(strip=True),
                'position': pos_match.group(1),
                'overall_rank': int(rank_el.get_text(strip=True)),
                'positional_rank': int(pos_match.group(2)),
                'value': int(value_el.get_text(strip=True)),
            })
        except ValueError:
            continue
    return rows


def _ktc_date(yymmdd):
    return datetime.strptime(yymmdd, '%y%m%d').date()


def parse_player_history(html):
    """Parse a KTC player page's 1QB history into daily points.

    Returns a list of dicts sorted by date: date, value, overall_rank, positional_rank.
    Raises ValueError if the page doesn't contain the expected data.
    """
    match = _ONEQB_SCRIPT_RE.search(html)
    if not match:
        raise ValueError('KTC player page has no pd-oneqb data')
    data = json.loads(match.group(1))

    values = {p['d']: p['v'] for p in data.get('overallValue') or []}
    if not values:
        raise ValueError('KTC player page has an empty value history')
    overall = {p['d']: p['v'] for p in data.get('overallRankHistory') or []}
    positional = {p['d']: p['v'] for p in data.get('positionalRankHistory') or []}

    points = [
        {
            'date': _ktc_date(d),
            'value': int(v),
            'overall_rank': overall.get(d),
            'positional_rank': positional.get(d),
        }
        for d, v in values.items()
    ]
    points.sort(key=lambda p: p['date'])
    return points


def parse_player_birthday(html):
    """Return the player's birthday (a date) from a KTC player page, or None."""
    match = _PLAYER_VAR_RE.search(html)
    if not match:
        return None
    try:
        player, _ = json.JSONDecoder().raw_decode(html[match.end():])
        ts = int(player.get('birthday') or 0)
    except (ValueError, TypeError):
        return None
    if ts <= 0:
        return None
    # KTC stores birthdays as a Unix timestamp around local midnight, so round to the
    # nearest UTC day to avoid landing on the day before.
    return datetime.fromtimestamp(ts + 12 * 3600, tz=timezone.utc).date()


def parse_date(value):
    """Parse a 'YYYY-MM-DD' string (as Sleeper stores birth_date) into a date, or None."""
    if not value or not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None

"""Match KTC players to Sleeper players. The first step that succeeds wins:

1. KTC_SLEEPER_OVERRIDES (hand-maintained, for the rare miss)
2. The DynastyProcess ID file (ktc_id -> sleeper_id)
3. Birthday + position + last name against our Players table
4. Exact name + position, when exactly one player fits and the birthdays don't disagree

Steps 3 and 4 never hand out a Sleeper id another KTC player already holds, and never
guess between several candidates. Anything still unmatched is logged by the sync so it
can be added to the overrides.
"""
import re
import unicodedata
from collections import defaultdict

from app.logic.player_values.ktc_parse import parse_date

# {ktc_player_id: sleeper_id}. Add an entry when the sync logs a player as unmatched.
# The KTC id is the trailing number in the player's KTC URL (e.g. ".../ja-marr-chase-1004").
KTC_SLEEPER_OVERRIDES = {}

_SUFFIXES = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}


def normalize_name(name):
    """'Ja'Marr Chase Jr.' -> 'jamarr chase'. Accents, punctuation and suffixes removed."""
    if not name:
        return ''
    ascii_name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode()
    tokens = re.sub(r"['.]", '', ascii_name.lower())
    tokens = re.sub(r'[^a-z0-9]+', ' ', tokens).split()
    while len(tokens) > 1 and tokens[-1] in _SUFFIXES:
        tokens.pop()
    return ' '.join(tokens)


def _last_name(normalized):
    return normalized.rsplit(' ', 1)[-1] if normalized else ''


class PlayerIndex:
    """Lookups over our Players rows for the fallback matching steps."""

    def __init__(self, players):
        self.by_birthday = defaultdict(list)   # (position, date) -> [sleeper_id]
        self.by_name = defaultdict(list)       # (position, normalized name) -> [sleeper_id]
        self.name_of = {}                      # sleeper_id -> normalized name
        self.birthday_of = {}                  # sleeper_id -> date or None
        for p in players:
            if not (p.sleeper_id and p.position):
                continue
            name = normalize_name(f'{p.first_name or ""} {p.last_name or ""}')
            born = parse_date(p.birth_date)
            self.name_of[p.sleeper_id] = name
            self.birthday_of[p.sleeper_id] = born
            self.by_name[(p.position, name)].append(p.sleeper_id)
            if born:
                self.by_birthday[(p.position, born)].append(p.sleeper_id)


def match_by_ids(ktc_player_id, dp_map, overrides=None):
    """Steps 1 and 2. Returns (sleeper_id, method) or (None, None)."""
    overrides = KTC_SLEEPER_OVERRIDES if overrides is None else overrides
    if ktc_player_id in overrides:
        return overrides[ktc_player_id], 'override'
    if ktc_player_id in dp_map:
        return dp_map[ktc_player_id], 'dynastyprocess'
    return None, None


def match_fallback(name, position, birthday, index, claimed=frozenset()):
    """Steps 3 and 4. Returns (sleeper_id, 'birthdate' | 'name') or (None, None).

    claimed: Sleeper ids already matched to other KTC players; never reused.
    """
    norm = normalize_name(name)

    # 3. Same position and birthday, and the same last name (breaks shared-birthday ties
    #    and rejects a lone candidate who is clearly someone else).
    if birthday:
        candidates = [sid for sid in index.by_birthday.get((position, birthday), [])
                      if sid not in claimed and _last_name(index.name_of[sid]) == _last_name(norm)]
        if len(candidates) == 1:
            return candidates[0], 'birthdate'
        if len(candidates) > 1:
            return None, None

    # 4. Same position and full name, unless both birthdays are known and differ.
    candidates = [sid for sid in index.by_name.get((position, norm), [])
                  if sid not in claimed
                  and not (birthday and index.birthday_of[sid] and index.birthday_of[sid] != birthday)]
    if len(candidates) == 1:
        return candidates[0], 'name'
    return None, None

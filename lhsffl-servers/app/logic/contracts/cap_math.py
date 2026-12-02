"""Release estimates for a player's current contract.

Pure functions over plain dicts, shared by the profile summary, the tests and the
cross-check script (app/scripts/check_contracts_vs_otc.py).

A season dict has the PlayerContractYears money columns (whole dollars, may be None)
plus 'season' and 'team'. A contract dict has 'team', 'status', 'year_signed' and
'guaranteed'.

Over The Cap's data has the season-by-season numbers but not its own dead money or
savings, so we compute them for a release before June 1 (everything hits that season).
Checked against OTC's pages: exact on simple contracts. Contracts with several option
bonuses lump exercised and unexercised options together, so those are marked unreliable
and get no estimates.
"""


def money(value):
    return value or 0


def current_season(today):
    """The NFL league year starts in mid-March; January and February still belong to last season."""
    return today.year if today.month >= 3 else today.year - 1


def first_cut_season(today):
    """The first season a team could still save money by releasing a player: this one
    during the offseason (March-August), otherwise next season."""
    return today.year if 3 <= today.month <= 8 else current_season(today) + 1


def active_contract(contracts):
    """The last contract in history order whose status is Active, or None."""
    active = [c for c in contracts if c.get('status') == 'Active']
    return active[-1] if active else None


def current_span(contract, seasons):
    """Seasons of the current contract: every season from the year it was signed. Not
    filtered by team: a player traded mid-contract keeps the deal, but OTC lists the
    new team on later seasons while the contract keeps the team that signed him."""
    if not contract or not contract.get('year_signed'):
        return []
    return sorted((s for s in seasons if s['season'] >= contract['year_signed']), key=lambda s: s['season'])


def is_void(season):
    """A void year: no cash, but still a cap hit or bonus proration. It exists only to
    spread bonus money and is never played."""
    return money(season.get('cash_paid')) == 0 and (
        money(season.get('cap_number')) > 0 or money(season.get('prorated_bonus')) > 0
        or money(season.get('option_bonus')) > 0)


def is_simple(span):
    """At most one option bonus. With several, OTC's data can't tell exercised options
    from future ones, and the estimate goes wrong (e.g. Mike Evans, Brock Purdy)."""
    return len({money(s.get('option_bonus')) for s in span if money(s.get('option_bonus')) > 0}) <= 1


def has_guarantee_conflict(contract, span):
    """The contract says nothing is guaranteed but a season lists guaranteed salary
    (J.K. Dobbins' 2026 deal). The file contradicts itself, so don't estimate."""
    return money(contract.get('guaranteed')) == 0 and any(money(s.get('guaranteed_salary')) > 0 for s in span)


def first_option_season(span):
    seasons = [s['season'] for s in span if money(s.get('option_bonus')) > 0]
    return min(seasons) if seasons else None


def option_exercised(span, today):
    """Whether the contract's option bonus has been exercised as of `today`: True, False,
    or None when we can't tell. OTC only counts an exercised option toward dead money.

    The data has no exercise date. An option whose first season is in the past was
    exercised (else its proration wouldn't be listed); one in a future season isn't yet.
    In its own season it's usually due in March, so March-April is unknown.
    """
    first = first_option_season(span)
    if first is None:
        return False
    now = current_season(today)
    if first < now:
        return True
    if first > now:
        return False
    return None if today.month in (3, 4) else True


def estimates_reliable(contract, span, today):
    """False also when the span has no season from now on: an 'Active' deal whose seasons
    are all past would otherwise show a confident 'no cap savings'."""
    has_future = any(s['season'] >= current_season(today) for s in span)
    return (has_future and is_simple(span) and not has_guarantee_conflict(contract, span)
            and option_exercised(span, today) is not None)


def release_estimates(span, cut_from, option_is_exercised):
    """{season: (dead_money, cap_savings)} for releasing the player before June 1 of each
    playable season from `cut_from` on.

    Dead money = bonus proration still to come (void years included, as it accelerates)
    + guaranteed salary still to come + option-bonus proration still to come, but only
    when the option has already been exercised (see option_exercised).
    """
    out = {}
    for i, season in enumerate(span):
        if season['season'] < cut_from or is_void(season):
            continue
        rest = span[i:]
        dead = sum(money(s.get('prorated_bonus')) + money(s.get('guaranteed_salary')) for s in rest)
        if option_is_exercised:
            dead += sum(money(s.get('option_bonus')) for s in rest)
        out[season['season']] = (dead, money(season.get('cap_number')) - dead)
    return out


def next_out(estimates):
    """The first season a release saves cap money: (season, dead_money, cap_savings) or None."""
    return next(((season, dead, savings) for season, (dead, savings) in sorted(estimates.items()) if savings > 0),
                None)

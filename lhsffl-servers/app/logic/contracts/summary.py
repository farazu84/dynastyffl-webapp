"""The player profile's Contract tab payload."""
from datetime import date

from app.models.player_contracts import PlayerContracts, PlayerContractYears
from app.logic.contracts import cap_math
from app.logic.contracts.cap_math import money

SOURCE = {'name': 'Over The Cap', 'url': 'https://overthecap.com', 'via': 'nflverse'}

_OTHER_BONUSES = ('roster_bonus', 'workout_bonus', 'per_game_roster_bonus', 'other_bonus')


def _contract_json(c):
    return {
        'team': c.team, 'type': c.contract_type, 'status': c.status,
        'year_signed': c.year_signed, 'years': c.years, 'total_value': c.total_value,
        'apy': c.apy, 'apy_cap_pct': c.apy_cap_pct, 'guaranteed': c.guaranteed,
        'amount_earned': c.amount_earned, 'percent_earned': c.percent_earned,
    }


def contract_summary(sleeper_id, today=None):
    """Current deal, every season's cap and cash (with release estimates on simple
    contracts) and every contract signed. None when we have no contract data."""
    today = today or date.today()
    contracts = PlayerContracts.query.filter_by(sleeper_id=sleeper_id).order_by(PlayerContracts.seq).all()
    years = (PlayerContractYears.query.filter_by(sleeper_id=sleeper_id)
             .order_by(PlayerContractYears.season).all())
    if not contracts and not years:
        return None

    now, cut_from = cap_math.current_season(today), cap_math.first_cut_season(today)
    seasons = [y.as_dict() for y in years]
    current = cap_math.active_contract([_contract_json(c) for c in contracts])
    span = cap_math.current_span(current, seasons)
    span_seasons = {s['season'] for s in span}
    reliable = bool(current) and cap_math.estimates_reliable(current, span, today)
    estimates = (cap_math.release_estimates(span, cut_from, cap_math.option_exercised(span, today))
                 if reliable else {})

    season_json = []
    for s in seasons:
        void = s['season'] >= now and cap_math.is_void(s)
        dead, savings = estimates.get(s['season'], (None, None))
        season_json.append({
            'season': s['season'], 'team': s['team'],
            'base_salary': None if void else s['base_salary'],  # void years carry placeholders
            'prorated_bonus': s['prorated_bonus'], 'option_bonus': s['option_bonus'],
            'other_bonuses': sum(money(s[k]) for k in _OTHER_BONUSES),
            'guaranteed_salary': s['guaranteed_salary'], 'cap_number': s['cap_number'],
            'cap_percent': s['cap_percent'], 'cash_paid': s['cash_paid'],
            'is_current_contract': s['season'] in span_seasons,
            'is_now': s['season'] == now,
            'is_void': void,
            'dead_money': dead, 'cap_savings': savings,
        })

    summary = None
    if current:
        summary = dict(current)
        if span:
            played = [s for s in span if not cap_math.is_void(s)]
            out = cap_math.next_out(estimates) if reliable else None
            summary.update({
                'has_season_data': True,
                'seasons_left': sum(1 for s in played if s['season'] >= now),
                'free_agent_year': (played[-1]['season'] + 1) if played else None,
                'future_guaranteed': sum(money(s['guaranteed_salary']) for s in span if s['season'] >= cut_from),
                'void_years': sum(1 for s in span if s['season'] >= now and cap_math.is_void(s)),
                'estimates_reliable': reliable,
                'next_out': {'season': out[0], 'dead_money': out[1], 'cap_savings': out[2]} if out else None,
            })
        else:
            # OTC's data often has no season breakdown for brand-new deals (most 2026
            # rookies). A new deal's own length still gives its end; an extension's years
            # sit on top of the old deal, so leave those unknown.
            end = None
            if (current['type'] not in (None, 'Extension') and current['year_signed'] and current['years']):
                end = current['year_signed'] + current['years'] - 1
            summary.update({
                'has_season_data': False,
                'seasons_left': max(0, end - now + 1) if end is not None else None,
                'free_agent_year': end + 1 if end is not None else None,
                'future_guaranteed': None,
                'void_years': None,
                'estimates_reliable': False,
                'next_out': None,
            })

    url = next((c.otc_url for c in contracts if c.otc_url), None)
    return {
        'source': dict(SOURCE, url=url or SOURCE['url']),
        'current': summary,
        'current_season': now,
        'first_cut_season': cut_from,
        'seasons': season_json,
        'history': [_contract_json(c) for c in reversed(contracts)],
    }

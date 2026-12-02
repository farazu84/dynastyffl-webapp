"""
Cross-check our release estimates (dead money and cap savings for a pre-June 1 cut)
against Over The Cap's own figures on its player pages, for a random sample of players.

Uses the same parsing (app.logic.contracts.source) and math (cap_math) as the sync and
the profile, but needs no database: it reads the nflverse file directly.

Run from the lhsffl-servers directory:
    venv/bin/python -m app.scripts.check_contracts_vs_otc [--sample 200] [--seed 1] [--cache DIR]

Exit code 0 when every reliable-contract season matches within $1,000, 1 otherwise.
"""
import argparse
import os
import random
import re
import sys
import time
from datetime import date

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from app.logic.contracts import cap_math, source  # noqa: E402

TOLERANCE = 1_000
REQUEST_DELAY_SECONDS = 2.0
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; lhsffl-check/1.0)'}


def _money(text):
    text = re.sub(r'<[^>]+>', '', text).strip()
    digits = re.sub(r'[^\d]', '', text)
    if not digits:
        return None
    return -int(digits) if text.startswith('(') else int(digits)


def otc_estimates(html):
    """{season: (dead_money, cap_savings)} from the page's current-contract table
    (the 'cut' = pre-June 1 option of its Dead Money & Cap Savings columns)."""
    start = html.find('<table class="contract current-contract')
    if start < 0:
        return None
    table = re.sub(r'\s+', ' ', html[start:html.find('</table>', start)])
    out = {}
    for tr in re.findall(r'<tr>(.*?)</tr>', table):
        year = re.match(r'<td>(\d{4})</td>', tr)
        dead = re.search(r'player-dead-money"><div class="cut"[^>]*>(.*?)</div>', tr)
        save = re.search(r'player-cap-savings"><div class="cut"[^>]*>(.*?)</div>', tr)
        if year and dead and save:
            out[int(year.group(1))] = (_money(dead.group(1)), _money(save.group(1)))
    return out


def fetch(url, cache):
    path = os.path.join(cache, re.sub(r'\W+', '_', url) + '.html') if cache else None
    if path and os.path.exists(path):
        with open(path) as f:
            return f.read()
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    time.sleep(REQUEST_DELAY_SECONDS)
    if path:
        with open(path, 'w') as f:
            f.write(resp.text)
    return resp.text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sample', type=int, default=200)
    parser.add_argument('--seed', type=int, default=20261128)
    parser.add_argument('--cache', help='directory to cache fetched OTC pages in')
    parser.add_argument('--file', help='a local historical_contracts.parquet instead of downloading')
    args = parser.parse_args()
    if args.cache:
        os.makedirs(args.cache, exist_ok=True)

    data = open(args.file, 'rb').read() if args.file else source.download()
    players = source.read_players(data)
    problems = source.Problems()
    today = date.today()
    cut_from = cap_math.first_cut_season(today)

    candidates = []
    for row in players.values():
        if not row.get('is_active') or not row.get('player_page'):
            continue
        contracts = source.contract_rows(0, row, problems)
        current = cap_math.active_contract(contracts)
        span = cap_math.current_span(current, source.season_rows(0, row, problems))
        if current and span:
            candidates.append((row, current, span))

    rng = random.Random(args.seed)
    rich = [c for c in candidates if (c[1]['apy'] or 0) >= 5_000_000]
    half = args.sample // 2
    sample = rng.sample(rich, min(half, len(rich)))
    rest = [c for c in candidates if c not in sample]
    sample += rng.sample(rest, min(args.sample - len(sample), len(rest)))

    checked = seasons_ok = seasons_total = skipped_unreliable = no_table = errors = 0
    misses = []
    for row, current, span in sample:
        if not cap_math.estimates_reliable(current, span, today):
            skipped_unreliable += 1
            continue
        try:
            otc = otc_estimates(fetch(row['player_page'], args.cache))
        except Exception as e:
            errors += 1
            print(f"  fetch failed: {row['player']}: {e}")
            continue
        if not otc:
            no_table += 1
            continue
        checked += 1
        ours = cap_math.release_estimates(span, cut_from, cap_math.option_exercised(span, today))
        for season, (dead, savings) in sorted(ours.items()):
            if season not in otc:
                continue
            seasons_total += 1
            o_dead, o_save = otc[season]
            if abs(dead - o_dead) <= TOLERANCE and abs(savings - o_save) <= TOLERANCE:
                seasons_ok += 1
            else:
                misses.append((row['player'], row['position'], season, dead, o_dead, savings, o_save, row['player_page']))

    print(f'\nSample {len(sample)} · release estimates from {cut_from}')
    print(f'  reliable contracts checked: {checked}')
    print(f'  skipped (several option bonuses or guarantee conflict, no estimates shown): {skipped_unreliable}')
    print(f'  no OTC contract table: {no_table} · fetch errors: {errors}')
    print(f'  seasons matching OTC within ${TOLERANCE:,}: {seasons_ok}/{seasons_total}')
    for name, pos, season, dead, o_dead, savings, o_save, url in misses:
        print(f'  MISS {name} ({pos}) {season}: dead ours {dead:,} / OTC {o_dead:,}; '
              f'savings ours {savings:,} / OTC {o_save:,}  {url}')
    return 0 if not misses and seasons_total else 1


if __name__ == '__main__':
    sys.exit(main())

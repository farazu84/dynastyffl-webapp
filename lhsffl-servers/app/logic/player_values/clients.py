"""HTTP access to KeepTradeCut, DynastyProcess and FantasyCalc.

KTC has no official API. We only read its normal public pages, spaced at least
KTC_REQUEST_DELAY_SECONDS apart, and never its protected bulk endpoints.
"""
import csv
import io
import logging
import time

import requests

logger = logging.getLogger(__name__)

KTC_BASE = 'https://keeptradecut.com'
# filters/format: offensive players only, 1QB values (the league is 1QB).
KTC_RANKINGS_PATH = '/dynasty-rankings?page={page}&filters=QB|WR|RB|TE&format=1'
KTC_PLAYER_PATH = '/dynasty-rankings/players/{slug}'
KTC_REQUEST_DELAY_SECONDS = 2.0
KTC_MAX_RANKINGS_PAGES = 30

DYNASTYPROCESS_IDS_URL = 'https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv'

# FantasyCalc terms: only this endpoint without written permission; refresh at most every 3 hours.
FANTASYCALC_VALUES_URL = (
    'https://api.fantasycalc.com/values/current'
    '?isDynasty=true&numQbs=1&numTeams=12&ppr=1&tep=none'
)

HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; lhsffl-sync/1.0)'}
TIMEOUT_SECONDS = 30


class KtcClient:
    """Fetches KTC pages, never faster than one request every KTC_REQUEST_DELAY_SECONDS."""

    def __init__(self, delay_seconds=KTC_REQUEST_DELAY_SECONDS, session=None):
        self.delay_seconds = delay_seconds
        self.session = session or requests
        self._last_request_at = None

    def _get(self, path):
        if self._last_request_at is not None:
            wait = self.delay_seconds - (time.monotonic() - self._last_request_at)
            if wait > 0:
                time.sleep(wait)
        try:
            resp = self.session.get(KTC_BASE + path, headers=HEADERS, timeout=TIMEOUT_SECONDS)
        finally:
            self._last_request_at = time.monotonic()
        resp.raise_for_status()
        return resp.text

    def rankings_page(self, page):
        return self._get(KTC_RANKINGS_PATH.format(page=page))

    def player_page(self, slug):
        return self._get(KTC_PLAYER_PATH.format(slug=slug))


def fetch_dynastyprocess_ktc_map():
    """Return {ktc_player_id: sleeper_id} from the DynastyProcess player ID file."""
    resp = requests.get(DYNASTYPROCESS_IDS_URL, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    resp.raise_for_status()
    mapping = {}
    for row in csv.DictReader(io.StringIO(resp.text)):
        ktc_id, sleeper_id = row.get('ktc_id'), row.get('sleeper_id')
        if ktc_id and sleeper_id and ktc_id.isdigit() and sleeper_id.isdigit():
            mapping[int(ktc_id)] = int(sleeper_id)
    return mapping


def fetch_fantasycalc_values():
    """Return FantasyCalc's current 1QB dynasty values (a list of dicts)."""
    resp = requests.get(FANTASYCALC_VALUES_URL, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()

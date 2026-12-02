import { ordinal, formatDuration } from '../../utils/formatters';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

// Sleeper stores height in inches as a string ("71") -> 5'11"
export const formatHeight = (h) => {
    const inches = parseInt(h, 10);
    if (!inches) return null;
    return `${Math.floor(inches / 12)}'${inches % 12}"`;
};

// years_exp counts completed NFL seasons: 0 -> "Rookie", 1 -> "2nd season".
export const seasonLabel = (yearsExp) => {
    if (yearsExp == null) return null;
    return yearsExp === 0 ? 'Rookie' : `${ordinal(yearsExp + 1)} season`;
};

// "Drafted 1.07 by Sharks · 2025 rookie draft"
export const draftLine = (draft) => {
    if (!draft) return null;
    return `Drafted ${draft.pick} by ${draft.team?.name ?? 'Unknown'} · ${draft.draft}`;
};

// "WR12 in league"
export const leagueRank = (position, rank) => (rank ? `${position || ''}${rank} in league` : null);

export const formatSignedNumber = (n) => {
    if (n == null) return '—';
    const sign = n > 0 ? '+' : n < 0 ? '−' : '';
    return `${sign}${Math.abs(n).toLocaleString('en-US')}`;
};

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

// "8 starts · 18.9 ppg as a starter · 2 yrs, 7 mos". Time on the team comes from the stint's
// dates, the same way the trade tree shows it; weeks on roster only when there are no dates.
export const stintSummary = (stint) => {
    if (!stint) return null;
    const ppg = stint.ppg != null ? `${stint.ppg.toFixed(1)} ppg as a starter` : 'no starts';
    const parts = [plural(stint.starts, 'start')];
    if (stint.starts) parts.push(ppg);
    parts.push(stint.start_date
        ? formatDuration(stint.start_date, stint.end_date)
        : `${plural(stint.weeks_on_roster, 'week')} on roster`);
    return parts.join(' · ');
};

// 'YYYY-MM-DD' -> "Sep 2022"
const monthYear = (iso) => {
    const [y, m] = iso.split('-').map(Number);
    return `${MONTHS[m - 1]} ${y}`;
};

// "Sep 2022 – Oct 2023", or "Oct 2023 – now" for the current team.
export const stintRange = (stint) => {
    if (!stint?.start_date) return '';
    return `${monthYear(stint.start_date)} – ${stint.end_date ? monthYear(stint.end_date) : 'now'}`;
};

// "1 yr, 9 mos", the same way the trade tree shows how long a player was held.
export const stintDuration = (stint) => (stint?.start_date ? formatDuration(stint.start_date, stint.end_date) : '');

// 'YYYY-MM-DD' -> "Oct 6, 2026" (UTC, no timezone shift); drafts fall back to their season.
export const historyDate = (item) => {
    if (item?.date) {
        const [y, m, d] = item.date.split('-').map(Number);
        return `${MONTHS[m - 1]} ${d}, ${y}`;
    }
    return item?.season ? String(item.season) : '';
};

export const HISTORY_KINDS = {
    trade: { label: 'Trade', icon: '⇄', tone: 'gold' },
    rookie_draft: { label: 'Rookie draft', icon: 'DR', tone: 'pos' },
    startup_draft: { label: 'Startup draft', icon: 'DR', tone: 'pos' },
    expansion: { label: 'Expansion draft', icon: 'EX', tone: 'pos' },
    expansion_loss: { label: 'Expansion draft', icon: 'EX', tone: 'muted' },
    waiver: { label: 'Waiver claim', icon: '+', tone: 'green' },
    free_agent: { label: 'Free agent', icon: '+', tone: 'green' },
    drop: { label: 'Dropped', icon: '−', tone: 'red' },
};

export const historyKind = (type) => HISTORY_KINDS[type] || { label: type, icon: '•', tone: 'muted' };

// Whole dollars -> "$35.0M", "$750K", "$0"; null -> "—". `signed` adds a + to positive amounts.
export const formatDollars = (n, { signed = false } = {}) => {
    if (n == null) return '—';
    const abs = Math.abs(n);
    // 999,500+ rounds to 1000K, so it gets the M format too.
    const body = abs >= 999500 ? `$${(abs / 1e6).toFixed(1)}M` : abs >= 1e3 ? `$${Math.round(abs / 1e3)}K` : `$${abs}`;
    const sign = n < 0 ? '−' : signed && n > 0 ? '+' : '';
    return `${sign}${body}`;
};

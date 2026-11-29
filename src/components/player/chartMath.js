/**
 * Pure helpers for the player value chart. The SVG draws in a fixed 1000x300 viewBox
 * stretched to the container; overlays (tooltip, markers, ticks) are positioned in %.
 */

export const VIEW_W = 1000;
export const VIEW_H = 300;
const DAY_MS = 86400000;

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export const RANGES = [
    { key: '6M', label: '6M', days: 182, description: 'past 6 months' },
    { key: '1Y', label: '1Y', days: 365, description: 'past year' },
    { key: '3Y', label: '3Y', days: 1095, description: 'past 3 years' },
    { key: 'ALL', label: 'All', days: null, description: null },
];

// 'YYYY-MM-DD' -> UTC midnight in ms (avoids local-timezone day shifts).
export const parseDay = (s) => {
    const [y, m, d] = s.split('-').map(Number);
    return Date.UTC(y, m - 1, d);
};

export const formatDay = (ms) => {
    const d = new Date(ms);
    return `${MONTHS[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`;
};

export const formatNumber = (n) => (n == null ? '—' : Number(n).toLocaleString('en-US'));

// API points ({d, v, pr, or}) -> chart points with a numeric time.
export const toChartPoints = (points) =>
    (points || []).map((p) => ({ t: parseDay(p.d), v: p.v, pr: p.pr, or: p.or }));

// Points within `days` of the latest point (null days = everything).
export const filterRange = (points, days) => {
    if (!points.length || days == null) return points;
    const cutoff = points[points.length - 1].t - days * DAY_MS;
    return points.filter((p) => p.t >= cutoff);
};

// Ranges worth offering: always 6M and All, plus 1Y/3Y only when history extends past them.
export const availableRanges = (points) => {
    if (!points.length) return RANGES.filter((r) => r.key === '6M' || r.key === 'ALL');
    const spanDays = (points[points.length - 1].t - points[0].t) / DAY_MS;
    return RANGES.filter((r, i) => {
        if (r.key === '6M' || r.key === 'ALL') return true;
        return spanDays > RANGES[i - 1].days;
    });
};

export const buildScales = (points) => {
    const t0 = points[0].t;
    const t1 = points[points.length - 1].t;
    let min = Infinity;
    let max = -Infinity;
    points.forEach((p) => {
        if (p.v < min) min = p.v;
        if (p.v > max) max = p.v;
    });
    const pad = (max - min) * 0.08 || 100;
    const lo = min - pad;
    const hi = max + pad;
    const span = t1 - t0 || 1;
    return {
        t0, t1, min, max,
        x: (t) => ((t - t0) / span) * VIEW_W,
        y: (v) => (1 - (v - lo) / (hi - lo)) * VIEW_H,
        // Horizontal position as a % of the plot width, for HTML overlays.
        pct: (t) => ((t - t0) / span) * 100,
    };
};

export const linePath = (points, scales) =>
    points
        .map((p, i) => `${i ? 'L' : 'M'}${scales.x(p.t).toFixed(1)} ${scales.y(p.v).toFixed(1)}`)
        .join(' ');

export const areaPath = (points, scales) =>
    points.length ? `${linePath(points, scales)} L${VIEW_W} ${VIEW_H} L0 ${VIEW_H} Z` : '';

// Index of the point closest in time to t (points sorted by t).
export const nearestIndex = (points, t) => {
    if (!points.length) return -1;
    let lo = 0;
    let hi = points.length - 1;
    while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (points[mid].t < t) lo = mid + 1;
        else hi = mid;
    }
    if (lo > 0 && t - points[lo - 1].t <= points[lo].t - t) return lo - 1;
    return lo;
};

// Month labels: every month for short ranges, thinning out as the range (or screen) grows.
export const monthTicks = (t0, t1, rangeKey, compact) => {
    const months = Math.max(1, (t1 - t0) / (30 * DAY_MS));
    const maxTicks = compact ? 4 : 8;
    const step = Math.max(1, Math.ceil(months / maxTicks));
    const showYear = rangeKey !== '6M' || new Date(t0).getUTCFullYear() !== new Date(t1).getUTCFullYear();

    const ticks = [];
    const start = new Date(t0);
    let m = Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 1);
    let i = 0;
    while (m <= t1) {
        const d = new Date(m);
        if (i % step === 0) {
            const year = `'${String(d.getUTCFullYear()).slice(2)}`;
            ticks.push({ t: m, label: showYear ? `${MONTHS[d.getUTCMonth()]} ${year}` : MONTHS[d.getUTCMonth()] });
        }
        i += 1;
        m = Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1);
    }
    return ticks;
};

// "+2,343 (+67%)" change from the first to the last point.
export const changeSummary = (points) => {
    if (points.length < 2) return null;
    const first = points[0].v;
    const last = points[points.length - 1].v;
    const diff = last - first;
    const sign = diff >= 0 ? '+' : '−';
    const percent = first ? Math.round((Math.abs(diff) / first) * 100) : 0;
    return { up: diff >= 0, text: `${sign}${formatNumber(Math.abs(diff))} (${sign}${percent}%)` };
};

import {
    parseDay, formatDay, toChartPoints, filterRange, availableRanges, buildScales,
    linePath, areaPath, nearestIndex, monthTicks, changeSummary, VIEW_W, VIEW_H,
} from './chartMath';

const series = (startIso, values) => {
    const start = parseDay(startIso);
    return values.map((v, i) => ({ t: start + i * 86400000, v, pr: 10, or: 30 }));
};

describe('chartMath', () => {
    test('parseDay and formatDay round-trip in UTC', () => {
        expect(formatDay(parseDay('2026-10-14'))).toBe('Oct 14, 2026');
    });

    test('toChartPoints maps API rows', () => {
        expect(toChartPoints([{ d: '2026-01-02', v: 5, pr: 3, or: 9 }]))
            .toEqual([{ t: parseDay('2026-01-02'), v: 5, pr: 3, or: 9 }]);
        expect(toChartPoints(null)).toEqual([]);
    });

    test('filterRange keeps points within N days of the latest', () => {
        const pts = series('2026-01-01', [1, 2, 3, 4, 5]);
        expect(filterRange(pts, 2).map((p) => p.v)).toEqual([3, 4, 5]);
        expect(filterRange(pts, null)).toBe(pts);
    });

    test('availableRanges only offers 1Y/3Y when history extends past the shorter range', () => {
        const short = series('2026-01-01', new Array(100).fill(1));
        expect(availableRanges(short).map((r) => r.key)).toEqual(['6M', 'ALL']);
        const twoYears = series('2024-01-01', new Array(730).fill(1));
        expect(availableRanges(twoYears).map((r) => r.key)).toEqual(['6M', '1Y', '3Y', 'ALL']);
        const oneYearish = series('2025-01-01', new Array(300).fill(1));
        expect(availableRanges(oneYearish).map((r) => r.key)).toEqual(['6M', '1Y', 'ALL']);
    });

    test('scales map first/last points to the plot edges with padding', () => {
        const pts = series('2026-01-01', [100, 200, 300]);
        const s = buildScales(pts);
        expect(s.x(pts[0].t)).toBe(0);
        expect(s.x(pts[2].t)).toBe(VIEW_W);
        expect(s.pct(pts[1].t)).toBe(50);
        expect(s.y(300)).toBeGreaterThan(0);
        expect(s.y(100)).toBeLessThan(VIEW_H);
        expect(s.y(300)).toBeLessThan(s.y(100));
    });

    test('flat series does not divide by zero', () => {
        const s = buildScales(series('2026-01-01', [500, 500]));
        expect(Number.isFinite(s.y(500))).toBe(true);
    });

    test('paths start with a move and the area closes', () => {
        const pts = series('2026-01-01', [1, 2]);
        const s = buildScales(pts);
        expect(linePath(pts, s)).toMatch(/^M0\.0 /);
        expect(areaPath(pts, s)).toMatch(/ Z$/);
        expect(areaPath([], s)).toBe('');
    });

    test('nearestIndex finds the closest point in time', () => {
        const pts = series('2026-01-01', [1, 2, 3]);
        const day = 86400000;
        expect(nearestIndex(pts, pts[0].t - 5 * day)).toBe(0);
        expect(nearestIndex(pts, pts[1].t + 0.4 * day)).toBe(1);
        expect(nearestIndex(pts, pts[1].t + 0.6 * day)).toBe(2);
        expect(nearestIndex(pts, pts[2].t + 9 * day)).toBe(2);
        expect(nearestIndex([], 0)).toBe(-1);
    });

    test('monthTicks labels month starts and thins long ranges', () => {
        const t0 = parseDay('2026-05-27');
        const t1 = parseDay('2026-11-27');
        expect(monthTicks(t0, t1, '6M', false).map((t) => t.label))
            .toEqual(['Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov']);
        const long = monthTicks(parseDay('2021-03-18'), t1, 'ALL', false);
        expect(long.length).toBeLessThanOrEqual(9);
        expect(long[0].label).toBe("Apr '21");
    });

    test('changeSummary formats signed change and percent', () => {
        expect(changeSummary(series('2026-01-01', [3488, 5831])))
            .toEqual({ up: true, text: '+2,343 (+67%)' });
        expect(changeSummary(series('2026-01-01', [200, 100])))
            .toEqual({ up: false, text: '−100 (−50%)' });
        expect(changeSummary(series('2026-01-01', [1]))).toBeNull();
    });
});

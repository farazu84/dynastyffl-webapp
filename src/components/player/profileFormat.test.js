import {
    formatHeight, seasonLabel, draftLine, leagueRank, formatSignedNumber,
    stintSummary, stintRange, stintDuration, historyDate, historyKind,
} from './profileFormat';

describe('profileFormat', () => {
    test('formatHeight converts inches', () => {
        expect(formatHeight('71')).toBe('5\'11"');
        expect(formatHeight(null)).toBeNull();
    });

    test('seasonLabel counts the current season', () => {
        expect(seasonLabel(0)).toBe('Rookie');
        expect(seasonLabel(1)).toBe('2nd season');
        expect(seasonLabel(10)).toBe('11th season');
        expect(seasonLabel(null)).toBeNull();
    });

    test('draftLine', () => {
        expect(draftLine({ pick: '1.07', team: { name: 'Sharks' }, draft: '2025 rookie draft' }))
            .toBe('Drafted 1.07 by Sharks · 2025 rookie draft');
        expect(draftLine(null)).toBeNull();
    });

    test('leagueRank', () => {
        expect(leagueRank('WR', 12)).toBe('WR12 in league');
        expect(leagueRank('WR', null)).toBeNull();
    });

    test('formatSignedNumber', () => {
        expect(formatSignedNumber(1419)).toBe('+1,419');
        expect(formatSignedNumber(-120)).toBe('−120');
        expect(formatSignedNumber(0)).toBe('0');
        expect(formatSignedNumber(null)).toBe('—');
    });

    test('stintSummary', () => {
        expect(stintSummary({ starts: 8, ppg: 18.9, weeks_on_roster: 8 }))
            .toBe('8 starts · 18.9 ppg as a starter · 8 weeks on roster');
        expect(stintSummary({ starts: 1, ppg: 20, weeks_on_roster: 1 }))
            .toBe('1 start · 20.0 ppg as a starter · 1 week on roster');
        expect(stintSummary({ starts: 0, ppg: null, weeks_on_roster: 2 }))
            .toBe('0 starts · 2 weeks on roster');
        expect(stintSummary({ starts: 18, ppg: 12.2, weeks_on_roster: 45, start_date: '2022-04-10', end_date: '2024-11-20' }))
            .toBe('18 starts · 12.2 ppg as a starter · 2 yrs, 7 mos');
    });

    test('stintRange and stintDuration use the move dates', () => {
        const stint = { start_date: '2022-09-08', end_date: '2024-06-15' };
        expect(stintRange(stint)).toBe('Sep 2022 – Jun 2024');
        expect(stintDuration(stint)).toBe('1 yr, 9 mos');
        expect(stintRange({ start_date: '2023-10-10', end_date: null })).toBe('Oct 2023 – now');
        expect(stintRange({})).toBe('');
    });

    test('historyDate uses the date, else the season', () => {
        expect(historyDate({ date: '2026-10-06' })).toBe('Oct 6, 2026');
        expect(historyDate({ date: null, season: 2025 })).toBe('2025');
    });

    test('historyKind falls back for unknown types', () => {
        expect(historyKind('trade').label).toBe('Trade');
        expect(historyKind('mystery').label).toBe('mystery');
    });
});

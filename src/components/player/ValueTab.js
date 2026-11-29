import React, { useEffect, useMemo, useState } from 'react';
import config from '../../config';
import { cachedFetch } from '../../utils/apiCache';
import ValueChart from './ValueChart';
import { toChartPoints } from './chartMath';
import { formatSignedNumber } from './profileFormat';

/** KTC stat column + value chart. Loads the daily history only when this tab opens. */
const ValueTab = ({ profile, sleeperId, compact }) => {
    const { player, ktc } = profile;
    const [history, setHistory] = useState(null);
    const [error, setError] = useState(null);

    useEffect(() => {
        let active = true;
        (async () => {
            try {
                const res = await cachedFetch(`${config.API_BASE_URL}/players/${sleeperId}/value-history`);
                if (!res.ok) throw new Error(`API error: ${res.status}`);
                const body = await res.json();
                if (!body.success) throw new Error(body.error || 'Failed to load values');
                if (active) setHistory(body);
            } catch (e) {
                if (active) setError(e.message);
            }
        })();
        return () => { active = false; };
    }, [sleeperId]);

    const points = useMemo(() => toChartPoints(history?.points), [history]);
    const change = ktc?.change_30d;
    const rows = [
        { label: 'KTC overall', value: ktc?.overall_rank != null ? `#${ktc.overall_rank}` : '—' },
        { label: 'Position rank', value: ktc?.positional_rank != null ? `${player.position}${ktc.positional_rank}` : '—' },
        { label: 'KTC value', value: ktc ? ktc.value.toLocaleString('en-US') : '—' },
        { label: '30-day change', value: change ? formatSignedNumber(change.value) : '—',
            tone: change ? (change.value >= 0 ? 'up' : 'down') : null },
    ];

    let chart;
    if (error) chart = <p className="pp-empty is-error">Couldn’t load value history: {error}</p>;
    else if (!history) chart = <p className="pp-empty">Loading values…</p>;
    else if (!points.length) chart = <p className="pp-empty">No KeepTradeCut value history for this player yet. KTC only ranks roughly the top 500 dynasty players.</p>;
    else chart = <ValueChart points={points} trades={history.trades} position={player.position} compact={compact} />;

    return (
        <div className="pp-value">
            <div className="pp-value-row">
                <dl className="pp-value-stats">
                    {rows.map((r) => (
                        <div className="pp-value-stat" key={r.label}>
                            <dt>{r.label}</dt>
                            <dd className={r.tone ? `is-${r.tone}` : undefined}>{r.value}</dd>
                        </div>
                    ))}
                </dl>
                <div className="pp-value-chart">{chart}</div>
            </div>
            <div className="pp-value-footer">
                <a href="https://keeptradecut.com" target="_blank" rel="noopener noreferrer">Values from KeepTradeCut ↗</a>
            </div>
        </div>
    );
};

export default ValueTab;

import React, { useMemo, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
    VIEW_W, VIEW_H, availableRanges, filterRange, buildScales, linePath, areaPath,
    nearestIndex, monthTicks, changeSummary, formatDay, formatNumber, parseDay,
} from './chartMath';
import '../../styles/ValueChart.css';

const SwapIcon = ({ size = 14, color = 'currentColor' }) => (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2.5"
        strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M7 7h13l-4-4" />
        <path d="M17 17H4l4 4" />
    </svg>
);

/**
 * Daily trade-value line chart with hover details and league trade markers.
 *
 * points:   [{t, v, pr, or}] sorted by t (see toChartPoints)
 * trades:   [{transaction_id, date, from_team, to_team}]
 * position: 'QB' | 'RB' | 'WR' | 'TE' — sets the line color and rank prefix
 */
const ValueChart = ({ points, trades = [], position, compact = false }) => {
    const ranges = useMemo(() => availableRanges(points), [points]);
    const [rangeKey, setRangeKey] = useState('6M');
    const [hoverIndex, setHoverIndex] = useState(null);
    const [activeTrade, setActiveTrade] = useState(null);

    const range = ranges.find((r) => r.key === rangeKey) || ranges[0];
    const visible = useMemo(() => filterRange(points, range.days), [points, range]);
    const scales = useMemo(() => buildScales(visible), [visible]);
    const paths = useMemo(() => ({ line: linePath(visible, scales), area: areaPath(visible, scales) }),
        [visible, scales]);
    const ticks = useMemo(() => monthTicks(scales.t0, scales.t1, range.key, compact),
        [scales, range.key, compact]);
    const change = useMemo(() => changeSummary(visible), [visible]);

    const visibleTrades = useMemo(() => trades
        .map((tr) => {
            const t = parseDay(tr.date);
            const p = visible[nearestIndex(visible, t)];
            return { ...tr, t, left: scales.pct(t), point: p };
        })
        .filter((tr) => tr.t >= scales.t0 && tr.t <= scales.t1),
    [trades, visible, scales]);

    const pickRange = (key) => {
        setRangeKey(key);
        setHoverIndex(null);
        setActiveTrade(null);
    };

    const handleMove = useCallback((e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        const clientX = e.touches?.[0]?.clientX ?? e.clientX;
        const f = Math.min(1, Math.max(0, (clientX - rect.left) / rect.width));
        setHoverIndex(nearestIndex(visible, scales.t0 + f * (scales.t1 - scales.t0)));
    }, [visible, scales]);
    const clearHover = useCallback(() => setHoverIndex(null), []);

    const last = visible[visible.length - 1];
    const lastTop = (scales.y(last.v) / VIEW_H) * 100;
    const hover = hoverIndex != null ? visible[hoverIndex] : null;
    const hoverLeft = hover ? scales.pct(hover.t) : 0;
    const rangeLabel = range.description || `since ${formatDay(points[0].t)}`;
    const posClass = `value-chart--${(position || 'wr').toLowerCase()}`;
    const rankLabel = (pr) => (pr != null ? `${position || ''}${pr}` : '—');

    return (
        <div className={`value-chart ${posClass}${compact ? ' value-chart--compact' : ''}`}>
            <div className="value-chart-toolbar">
                <div className="value-chart-change">
                    {change && (
                        <span className={`value-chart-delta ${change.up ? 'is-up' : 'is-down'}`}>{change.text}</span>
                    )}
                    <span className="value-chart-range-label">{rangeLabel}</span>
                </div>
                <div className="value-chart-ranges" role="group" aria-label="Time range">
                    {ranges.map((r) => (
                        <button key={r.key} type="button" aria-pressed={r.key === range.key}
                            className={`value-chart-range${r.key === range.key ? ' is-active' : ''}`}
                            onClick={() => pickRange(r.key)}>
                            {r.label}
                        </button>
                    ))}
                </div>
            </div>

            <div className="value-chart-body">
                <div className="value-chart-plot">
                    <div className="value-chart-grid" style={{ top: '25%' }} />
                    <div className="value-chart-grid" style={{ top: '50%' }} />
                    <div className="value-chart-grid" style={{ top: '75%' }} />
                    <div className="value-chart-baseline" />

                    <svg className="value-chart-svg" viewBox={`0 0 ${VIEW_W} ${VIEW_H}`} preserveAspectRatio="none"
                        role="img" aria-label={`KTC value ${rangeLabel}: ${formatNumber(visible[0].v)} to ${formatNumber(last.v)}`}>
                        <defs>
                            <linearGradient id="valueChartFill" x1="0" y1="0" x2="0" y2="1">
                                <stop offset="0" className="value-chart-stop-top" />
                                <stop offset="1" className="value-chart-stop-bottom" />
                            </linearGradient>
                        </defs>
                        <path d={paths.area} fill="url(#valueChartFill)" stroke="none" />
                        <path d={paths.line} className="value-chart-line" vectorEffect="non-scaling-stroke" />
                    </svg>

                    <div className="value-chart-hit"
                        onMouseMove={handleMove} onMouseLeave={clearHover}
                        onTouchStart={handleMove} onTouchMove={handleMove} onTouchEnd={clearHover} />

                    {visibleTrades.map((tr) => {
                        const active = activeTrade === tr.transaction_id;
                        const label = `${tr.from_team || 'Unknown'} → ${tr.to_team || 'Unknown'}`;
                        return (
                            <React.Fragment key={tr.transaction_id}>
                                <div className="value-chart-trade-line" style={{ left: `${tr.left}%` }} />
                                <Link to={`/archive/trades/${tr.transaction_id}`} className="value-chart-trade-marker"
                                    style={{ left: `${tr.left}%` }}
                                    aria-label={`League trade on ${formatDay(tr.t)}: ${label}. Open trade tree.`}
                                    onMouseEnter={() => setActiveTrade(tr.transaction_id)}
                                    onMouseLeave={() => setActiveTrade(null)}
                                    onFocus={() => setActiveTrade(tr.transaction_id)}
                                    onBlur={() => setActiveTrade(null)}>
                                    <span className="value-chart-trade-dot"><SwapIcon /></span>
                                </Link>
                                {active && (
                                    <div className={`value-chart-popover value-chart-trade-popover${tr.left > 60 ? ' is-left' : ''}`}
                                        style={{ left: `${tr.left}%` }}>
                                        <div className="value-chart-popover-kicker">League trade · {formatDay(tr.t)}</div>
                                        <div className="value-chart-popover-title">{label}</div>
                                        {tr.point && (
                                            <div className="value-chart-popover-meta">
                                                Value that day: {formatNumber(tr.point.v)} · {rankLabel(tr.point.pr)}
                                            </div>
                                        )}
                                        <div className="value-chart-popover-cta">Click to open the trade tree</div>
                                    </div>
                                )}
                            </React.Fragment>
                        );
                    })}

                    {hover && (
                        <>
                            <div className="value-chart-crosshair" style={{ left: `${hoverLeft}%` }} />
                            <div className="value-chart-dot"
                                style={{ left: `${hoverLeft}%`, top: `${(scales.y(hover.v) / VIEW_H) * 100}%` }} />
                            <div className={`value-chart-popover value-chart-tooltip${hoverLeft > 60 ? ' is-left' : ''}`}
                                style={{ left: `${hoverLeft}%` }}>
                                <div className="value-chart-tooltip-date">{formatDay(hover.t)}</div>
                                <div className="value-chart-tooltip-value">{formatNumber(hover.v)}</div>
                                <div className="value-chart-tooltip-rank">
                                    <strong>{rankLabel(hover.pr)}</strong>
                                    {hover.or != null && <> · #{hover.or} overall</>}
                                </div>
                            </div>
                        </>
                    )}
                </div>

                <div className="value-chart-axis">
                    {lastTop > 14 && <span className="value-chart-axis-max">{formatNumber(scales.max)}</span>}
                    {lastTop < 86 && <span className="value-chart-axis-min">{formatNumber(scales.min)}</span>}
                    <span className="value-chart-axis-last" style={{ top: `${lastTop}%` }}>{formatNumber(last.v)}</span>
                </div>
            </div>

            <div className="value-chart-ticks-row">
                <div className="value-chart-ticks">
                    {ticks.map((tk) => (
                        <span key={tk.t} className="value-chart-tick" style={{ left: `${scales.pct(tk.t)}%` }}>{tk.label}</span>
                    ))}
                </div>
                <div className="value-chart-axis-spacer" />
            </div>
        </div>
    );
};

export default ValueChart;

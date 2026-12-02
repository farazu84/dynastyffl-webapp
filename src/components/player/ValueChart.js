import React, { useMemo, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
    VIEW_W, VIEW_H, availableRanges, filterRange, buildScales, linePath, areaPath,
    nearestIndex, monthTicks, changeSummary, formatDay, formatNumber, parseDay,
} from './chartMath';
import { historyKind } from './profileFormat';
import '../../styles/ValueChart.css';

const SwapIcon = ({ size = 14, color = 'currentColor' }) => (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2.5"
        strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M7 7h13l-4-4" />
        <path d="M17 17H4l4 4" />
    </svg>
);

// Moves closer than this (percent of the chart width) share one marker so they don't overlap.
const GROUP_PCT = 4;
// When moves share a marker, it shows the most important one's icon.
const MOVE_PRIORITY = ['trade', 'startup_draft', 'rookie_draft', 'expansion', 'waiver', 'free_agent',
    'expansion_loss', 'drop'];
const MAX_LISTED = 4;

const priority = (type) => {
    const i = MOVE_PRIORITY.indexOf(type);
    return i === -1 ? MOVE_PRIORITY.length : i;
};

// Drafts have no date on record and sit on May 1 of their season.
const moveDate = (m) => (m.estimated_date ? `${new Date(m.t).getUTCFullYear()} season` : formatDay(m.t));

/** Visible moves grouped into markers: [{key, left, lead, moves, trade, point}]. */
const groupMoves = (moves, visible, scales) => {
    const groups = [];
    moves
        .map((m) => ({ ...m, t: parseDay(m.date) }))
        .filter((m) => m.t >= scales.t0 && m.t <= scales.t1)
        .sort((a, b) => a.t - b.t)
        .forEach((m) => {
            const left = scales.pct(m.t);
            const group = groups[groups.length - 1];
            if (group && left - group.left < GROUP_PCT) group.moves.push(m);
            else groups.push({ left, moves: [m] });
        });
    return groups.map((g) => {
        const lead = g.moves.reduce((best, m) => (priority(m.type) < priority(best.type) ? m : best));
        return {
            key: `${g.moves[0].t}-${g.moves[0].type}-${g.moves[0].transaction_id}`,
            left: g.left,
            moves: g.moves,
            lead,
            trade: g.moves.find((m) => m.type === 'trade' && m.transaction_id),
            point: visible[nearestIndex(visible, lead.t)],
        };
    });
};

/**
 * Daily trade-value line chart with hover details and league move markers (drafts,
 * trades, adds, drops).
 *
 * points:   [{t, v, pr, or}] sorted by t (see toChartPoints)
 * moves:    [{type, date, estimated_date, title, transaction_id}]
 * position: 'QB' | 'RB' | 'WR' | 'TE' — sets the line color and rank prefix
 */
const ValueChart = ({ points, moves = [], position, compact = false }) => {
    const ranges = useMemo(() => availableRanges(points), [points]);
    const [rangeKey, setRangeKey] = useState('6M');
    const [hoverIndex, setHoverIndex] = useState(null);
    const [activeMove, setActiveMove] = useState(null);

    const range = ranges.find((r) => r.key === rangeKey) || ranges[0];
    const visible = useMemo(() => filterRange(points, range.days), [points, range]);
    const scales = useMemo(() => buildScales(visible), [visible]);
    const paths = useMemo(() => ({ line: linePath(visible, scales), area: areaPath(visible, scales) }),
        [visible, scales]);
    const ticks = useMemo(() => monthTicks(scales.t0, scales.t1, range.key, compact),
        [scales, range.key, compact]);
    const change = useMemo(() => changeSummary(visible), [visible]);

    const markers = useMemo(() => groupMoves(moves, visible, scales), [moves, visible, scales]);

    const pickRange = (key) => {
        setRangeKey(key);
        setHoverIndex(null);
        setActiveMove(null);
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

                    {markers.map((mk) => {
                        const active = activeMove === mk.key;
                        const kind = historyKind(mk.lead.type);
                        const single = mk.moves.length === 1;
                        const summary = mk.moves.map((m) => `${historyKind(m.type).label} on ${moveDate(m)}: ${m.title}`).join('; ');
                        const show = () => setActiveMove(mk.key);
                        const hide = () => setActiveMove(null);
                        const handlers = { onMouseEnter: show, onMouseLeave: hide, onFocus: show, onBlur: hide };
                        const dot = (
                            <span className="value-chart-move-dot">
                                {mk.lead.type === 'trade' ? <SwapIcon /> : kind.icon}
                                {!single && <span className="value-chart-move-count">{mk.moves.length}</span>}
                            </span>
                        );
                        return (
                            <React.Fragment key={mk.key}>
                                <div className={`value-chart-move-line is-${kind.tone}`} style={{ left: `${mk.left}%` }} />
                                {mk.trade ? (
                                    <Link to={`/archive/trades/${mk.trade.transaction_id}`} {...handlers}
                                        className={`value-chart-move-marker is-${kind.tone}`} style={{ left: `${mk.left}%` }}
                                        aria-label={`${summary}. Open trade tree.`}>
                                        {dot}
                                    </Link>
                                ) : (
                                    <button type="button" {...handlers} onClick={() => setActiveMove(active ? null : mk.key)}
                                        className={`value-chart-move-marker is-${kind.tone}`} style={{ left: `${mk.left}%` }}
                                        aria-label={summary}>
                                        {dot}
                                    </button>
                                )}
                                {active && (
                                    <div className={`value-chart-popover value-chart-move-popover is-${kind.tone}${mk.left > 60 ? ' is-left' : ''}`}
                                        style={{ left: `${mk.left}%` }}>
                                        {single ? (
                                            <>
                                                <div className="value-chart-popover-kicker">{kind.label} · {moveDate(mk.lead)}</div>
                                                <div className="value-chart-popover-title">{mk.lead.title}</div>
                                            </>
                                        ) : (
                                            <>
                                                <div className="value-chart-popover-kicker">{mk.moves.length} moves</div>
                                                <ul className="value-chart-move-list">
                                                    {mk.moves.slice(0, MAX_LISTED).map((m) => (
                                                        <li key={`${m.type}-${m.transaction_id}-${m.t}`}>
                                                            <span className={`value-chart-move-kind is-${historyKind(m.type).tone}`}>
                                                                {historyKind(m.type).label} · {moveDate(m)}
                                                            </span>
                                                            {m.title}
                                                        </li>
                                                    ))}
                                                    {mk.moves.length > MAX_LISTED && (
                                                        <li className="value-chart-move-more">and {mk.moves.length - MAX_LISTED} more</li>
                                                    )}
                                                </ul>
                                            </>
                                        )}
                                        {mk.point && (
                                            <div className="value-chart-popover-meta">
                                                {mk.lead.estimated_date ? 'Value then' : 'Value that day'}: {formatNumber(mk.point.v)} · {rankLabel(mk.point.pr)}
                                            </div>
                                        )}
                                        {mk.trade && <div className="value-chart-popover-cta">Click to open the trade tree</div>}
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

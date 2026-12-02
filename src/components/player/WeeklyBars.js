import React from 'react';

/**
 * Weekly points as vertical bars that fill their container's height.
 * weeks: [{ key, label, points, started, onRoster, played }]
 * Filled = started, outlined = bench, dashed stub = on a roster but didn't play (bye,
 * injury, inactive), grey stub = not on a league roster.
 */
const WeeklyBars = ({ weeks, showValues = true, decimals = 1, className = '' }) => {
    const max = Math.max(1, ...weeks.map((w) => (w.onRoster ? w.points || 0 : 0)));

    return (
        <div className={`pp-bars ${className}`}>
            <div className="pp-bars-plot">
                <div className="pp-bars-grid" style={{ top: '25%' }} />
                <div className="pp-bars-grid" style={{ top: '50%' }} />
                <div className="pp-bars-grid" style={{ top: '75%' }} />
                {weeks.map((w) => {
                    const dnp = w.onRoster && w.played === false;
                    let state = 'off';
                    if (dnp) state = 'dnp';
                    else if (w.onRoster) state = w.started ? 'start' : 'bench';
                    const pct = w.onRoster && !dnp ? Math.max(3, Math.round(((w.points || 0) / max) * 82)) : 4;
                    let title = `${w.label}: not on roster`;
                    if (dnp) title = `${w.label}: didn't play (bye, injury or inactive)`;
                    else if (w.onRoster) title = `${w.label}: ${(w.points || 0).toFixed(1)} pts (${w.started ? 'started' : 'bench'})`;
                    let valueText = '–';
                    if (dnp) valueText = 'DNP';
                    else if (w.onRoster) valueText = (w.points || 0).toFixed(decimals);
                    return (
                        <div className="pp-bar-col" key={w.key} title={title}>
                            {showValues && (
                                <span className={`pp-bar-value${dnp ? ' is-dnp' : ''}`}>{valueText}</span>
                            )}
                            <div className={`pp-bar pp-bar--${state}`} style={{ height: `${pct}%` }} />
                        </div>
                    );
                })}
            </div>
            <div className="pp-bars-labels">
                {weeks.map((w) => <span key={w.key}>{w.short ?? w.label}</span>)}
            </div>
        </div>
    );
};

export default WeeklyBars;

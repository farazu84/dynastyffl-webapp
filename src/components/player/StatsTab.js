import React, { useState } from 'react';
import WeeklyBars from './WeeklyBars';

const fmt = (n) => (n == null ? '—' : n.toFixed(1));

const StatsTab = ({ profile }) => {
    const { player, career, game_logs: logs } = profile;
    const years = Object.keys(logs).sort((a, b) => b - a);
    const [season, setSeason] = useState(years[0]);

    if (!career.seasons.length) {
        return <p className="pp-empty">No games on a league roster yet.</p>;
    }

    const weeks = (logs[season] || []).map((w) => ({
        key: w.week,
        label: `Week ${w.week}`,
        short: w.week,
        points: w.points,
        started: w.started,
        onRoster: w.on_roster,
        played: w.played,
    }));
    const total = career.total;

    return (
        <div className="pp-stats">
            <section className="pp-section">
                <h3>Career</h3>
                <div className="pp-table-wrap">
                    <table className="pp-table">
                        <thead>
                            <tr>
                                <th scope="col" className="is-left">Season</th>
                                <th scope="col" className="is-left">Team(s)</th>
                                <th scope="col">GP</th>
                                <th scope="col">Starts</th>
                                <th scope="col">Pts</th>
                                <th scope="col">PPG</th>
                                <th scope="col">Pos rank</th>
                            </tr>
                        </thead>
                        <tbody>
                            {career.seasons.map((s) => (
                                <tr key={s.year}>
                                    <th scope="row" className="is-left">{s.year}</th>
                                    <td className="is-left is-teams">{s.teams.join(', ')}</td>
                                    <td>{s.games}</td>
                                    <td>{s.starts}</td>
                                    <td>{fmt(s.points)}</td>
                                    <td>{fmt(s.ppg)}</td>
                                    <td className="is-pos">{s.points_rank ? `${player.position}${s.points_rank}` : '—'}</td>
                                </tr>
                            ))}
                            <tr className="is-total">
                                <th scope="row" className="is-left">Career</th>
                                <td className="is-left is-teams">{total.teams} {total.teams === 1 ? 'team' : 'teams'}</td>
                                <td>{total.games}</td>
                                <td>{total.starts}</td>
                                <td>{fmt(total.points)}</td>
                                <td>{fmt(total.ppg)}</td>
                                <td>—</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </section>

            <section className="pp-card pp-log">
                <div className="pp-card-head">
                    <h3>Game log</h3>
                    <label className="pp-select-label">
                        Season
                        <select className="pp-select" value={season} onChange={(e) => setSeason(e.target.value)}>
                            {years.map((y) => <option key={y} value={y}>{y}</option>)}
                        </select>
                    </label>
                </div>
                <WeeklyBars weeks={weeks} decimals={0} className="pp-bars--log" />
                <div className="pp-legend">
                    <span><i className="pp-swatch pp-swatch--start" />Started</span>
                    <span><i className="pp-swatch pp-swatch--bench" />Bench</span>
                    <span><i className="pp-swatch pp-swatch--dnp" />Didn’t play</span>
                    <span><i className="pp-swatch pp-swatch--off" />Not on roster</span>
                </div>
            </section>
        </div>
    );
};

export default StatsTab;

import React from 'react';
import { Link } from 'react-router-dom';
import TradeAssets from './TradeAssets';
import { historyDate, historyKind, stintSummary, stintRange, stintDuration } from './profileFormat';

const MedalIcon = () => (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
        strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M12 15a6 6 0 1 0 0-12 6 6 0 0 0 0 12z" /><path d="M8.2 13.9 7 22l5-3 5 3-1.2-8.1" />
    </svg>
);

const HistoryTab = ({ profile }) => {
    const { player, history, teams, honors } = profile;
    // "Now" entry: his current team, with his stint there (none yet after an offseason move).
    const currentStint = teams.find((t) => t.is_current);
    const current = player.league_team_id
        ? { name: player.league_team, summary: currentStint ? stintSummary(currentStint) : 'No games for them yet' }
        : null;
    const maxPoints = Math.max(1, ...teams.map((t) => t.points));

    return (
        <div className="pp-history">
            <section className="pp-history-main">
                <h3>League history</h3>
                {history.length === 0 && !current ? (
                    <p className="pp-empty">No league history yet.</p>
                ) : (
                    <ol className="pp-timeline">
                        {history.map((item, i) => {
                            const kind = historyKind(item.type);
                            return (
                                <li className="pp-timeline-item" key={`${item.type}-${item.transaction_id ?? i}`}>
                                    <span className={`pp-dot pp-dot--${kind.tone}`}>{kind.icon}</span>
                                    <div className="pp-timeline-body">
                                        <span className={`pp-timeline-kind is-${kind.tone}`}>{kind.label} · {historyDate(item)}</span>
                                        <span className="pp-timeline-title">{item.title}</span>
                                        {item.sides && <TradeAssets sides={item.sides} layout="columns" />}
                                        {item.type === 'trade' && item.transaction_id && (
                                            <Link to={`/archive/trades/${item.transaction_id}`} className="pp-link">View trade tree →</Link>
                                        )}
                                    </div>
                                </li>
                            );
                        })}
                        {current && (
                            <li className="pp-timeline-item is-last">
                                <span className="pp-dot pp-dot--green">●</span>
                                <div className="pp-timeline-body">
                                    <span className="pp-timeline-kind is-green">Now</span>
                                    <span className="pp-timeline-title">On {current.name}</span>
                                    <span className="pp-timeline-detail">{current.summary}</span>
                                </div>
                            </li>
                        )}
                    </ol>
                )}
            </section>

            <aside className="pp-history-side">
                <h3>Teams played for</h3>
                {teams.length === 0 && <p className="pp-empty">None yet.</p>}
                {teams.map((t, i) => (
                    <div className="pp-team-card" key={`${t.team.roster_id}-${i}`}>
                        <div className="pp-team-card-head">
                            {t.team.team_id
                                ? <Link to={`/teams/${t.team.team_id}`} className="pp-team-card-name">{t.team.name}</Link>
                                : <span className="pp-team-card-name">{t.team.name}</span>}
                        </div>
                        <div className="pp-meter"><div style={{ width: `${Math.max(2, Math.round((t.points / maxPoints) * 100))}%` }} /></div>
                        <span className="pp-team-card-stats">
                            {t.starts} {t.starts === 1 ? 'start' : 'starts'} · {t.points.toFixed(1)} pts · {t.ppg != null ? t.ppg.toFixed(1) : '—'} ppg
                        </span>
                        {t.start_date && (
                            <span className="pp-team-card-weeks">{stintDuration(t)} · {stintRange(t)}</span>
                        )}
                    </div>
                ))}

                {honors.length > 0 && (
                    <>
                        <h3 className="pp-honors-title">Honors</h3>
                        <ul className="pp-honors">
                            {honors.map((h) => (
                                <li key={`${h.key}-${h.label}`}>
                                    <MedalIcon />
                                    <div>
                                        <span className="pp-honor-label">{h.label}{h.rank ? ` · ${h.rank}` : ''}</span>
                                        {h.detail && <span className="pp-honor-detail">{h.detail}</span>}
                                    </div>
                                </li>
                            ))}
                        </ul>
                    </>
                )}
            </aside>
        </div>
    );
};

export default HistoryTab;

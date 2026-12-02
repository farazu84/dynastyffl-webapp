import React from 'react';
import WeeklyBars from './WeeklyBars';
import TradeAssets from './TradeAssets';
import { leagueRank, formatSignedNumber, historyDate, historyKind } from './profileFormat';

const Tile = ({ label, value, sub, subTone }) => (
    <div className="pp-tile">
        <span className="pp-tile-label">{label}</span>
        <span className="pp-tile-value">{value}</span>
        {sub && <span className={`pp-tile-sub${subTone ? ` is-${subTone}` : ''}`}>{sub}</span>}
    </div>
);

const OverviewTab = ({ profile }) => {
    const { player, season, ktc, recent, latest_move: move } = profile;
    const careerTotal = profile.career?.total;
    const pos = player.position;
    const ktcChange = ktc?.change_6m;

    const weeks = recent.weeks.map((w) => ({
        key: `${w.year}-${w.week}`,
        label: `Wk ${w.week}, ${w.year}`,
        short: `Wk ${w.week}`,
        points: w.points,
        started: w.started,
        onRoster: true,
    }));
    const kind = move ? historyKind(move.type) : null;

    return (
        <div className="pp-overview">
            <div className="pp-tiles">
                <Tile label={season ? `${season.year} PPG` : 'PPG'} value={season?.ppg?.toFixed(1) ?? '—'}
                    sub={season && leagueRank(pos, season.ppg_rank)} subTone="pos" />
                <Tile label={season ? `${season.year} points` : 'Points'} value={season ? season.points.toFixed(1) : '—'}
                    sub={season && [leagueRank(pos, season.points_rank), `${season.games} games`].filter(Boolean).join(' · ')}
                    subTone="pos" />
                <Tile label="Career starts" value={careerTotal ? careerTotal.starts : '—'}
                    sub={careerTotal?.points_per_start != null ? `${careerTotal.points_per_start.toFixed(1)} pts per start` : null} />
                <Tile label="KTC value" value={ktc ? ktc.value.toLocaleString('en-US') : '—'}
                    sub={ktcChange && `${formatSignedNumber(ktcChange.value)}${ktcChange.percent != null ? ` (${formatSignedNumber(ktcChange.percent)}%)` : ''} · 6M`}
                    subTone={ktcChange && (ktcChange.value >= 0 ? 'up' : 'down')} />
            </div>

            <div className="pp-overview-row">
                <section className="pp-card pp-recent">
                    <div className="pp-card-head">
                        <h3>Recent form · last {weeks.length || 6} weeks</h3>
                        {recent.average != null && <span className="pp-card-aside">Average: <strong>{recent.average.toFixed(1)}</strong> pts</span>}
                    </div>
                    {weeks.length
                        ? <WeeklyBars weeks={weeks} className="pp-bars--fill" />
                        : <p className="pp-empty">No league games yet.</p>}
                </section>

                <section className="pp-card pp-latest">
                    <h3>Latest move</h3>
                    {move ? (
                        <>
                            <div className="pp-latest-head">
                                <span className={`pp-dot pp-dot--${kind.tone}`}>{kind.icon}</span>
                                <div>
                                    <span className="pp-latest-title">{kind.label} · {move.title}</span>
                                    <span className="pp-latest-date">{historyDate(move)}</span>
                                </div>
                            </div>
                            {move.sides && <TradeAssets sides={move.sides} layout="rows" />}
                        </>
                    ) : (
                        <p className="pp-empty">{player.league_team_id ? 'No move on record.' : 'Not on a league roster.'}</p>
                    )}
                </section>
            </div>
        </div>
    );
};

export default OverviewTab;

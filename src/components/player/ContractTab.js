import React, { useState } from 'react';
import { formatDollars } from './profileFormat';

const Tile = ({ label, value, sub, subTone }) => (
    <div className="pp-tile">
        <span className="pp-tile-label">{label}</span>
        <span className="pp-tile-value">{value}</span>
        {sub && <span className={`pp-tile-sub${subTone ? ` is-${subTone}` : ''}`}>{sub}</span>}
    </div>
);

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
const pct = (n) => `${(n * 100).toFixed(1)}%`;

// "Drafted" reads oddly as a deal type; everything else is shown as OTC names it.
const dealType = (type) => (type === 'Drafted' ? 'Rookie' : type);

// "4-year extension signed 2024"
const DEAL_WORDS = { Drafted: 'rookie deal', Extension: 'extension', Franchise: 'franchise tag', Transition: 'transition tag' };
const dealLine = (c) => [
    c.years ? `${c.years}-year` : null,
    DEAL_WORDS[c.type] || (c.type ? `${c.type} deal` : 'deal'),
    c.year_signed ? `signed ${c.year_signed}` : null,
].filter(Boolean).join(' ');

const OtcLink = ({ source, children }) => (
    <a href={source.url} target="_blank" rel="noopener noreferrer" className="pp-link">{children}</a>
);

const Summary = ({ current, firstCut, source }) => {
    const out = current.next_out;
    return (
        <>
            <div className="pp-contract-head">
                <p className="pp-contract-line">
                    <strong>{current.team}</strong> · {dealLine(current)}
                    {current.seasons_left != null && <> · <strong>{plural(current.seasons_left, 'season')} left</strong></>}
                    {current.free_agent_year && <> · Free Agent in {current.free_agent_year}</>}
                </p>
                {out && <span className="pp-contract-badge">First out: {out.season}</span>}
            </div>
            <div className="pp-tiles">
                <Tile label="Avg per year" value={formatDollars(current.apy)}
                    sub={current.apy_cap_pct != null ? `${pct(current.apy_cap_pct)} of the cap` : null} subTone="pos" />
                <Tile label="Total value" value={formatDollars(current.total_value)}
                    sub={current.amount_earned != null
                        ? `${formatDollars(current.amount_earned)} earned${current.percent_earned != null ? ` (${Math.round(current.percent_earned * 100)}%)` : ''}`
                        : null} />
                <Tile label="Guaranteed" value={formatDollars(current.guaranteed)}
                    sub={current.future_guaranteed == null ? 'Year-by-year split not available'
                        : current.future_guaranteed
                            ? `${formatDollars(current.future_guaranteed)} still guaranteed from ${firstCut}`
                            : 'No future salary guaranteed'} />
                {current.estimates_reliable ? (
                    <Tile label="Next out" value={out ? out.season : '—'}
                        sub={out ? `Saves ${formatDollars(out.cap_savings)} · ${formatDollars(out.dead_money)} dead`
                            : 'No cap savings from a release'}
                        subTone={out ? 'up' : null} />
                ) : (
                    <Tile label="Next out" value="—"
                        sub={<OtcLink source={source}>See Over The Cap ↗</OtcLink>} />
                )}
            </div>
        </>
    );
};

// One bar per season of the current deal, sized by cap hit.
const Timeline = ({ span, now, outSeason, reliable }) => {
    const maxCap = Math.max(1, ...span.map((s) => s.cap_number || 0));
    return (
        <section className="pp-card pp-contract-timeline">
            <div className="pp-card-head">
                <h3>Contract timeline · cap hit</h3>
                {reliable && <span className="pp-card-aside">If released before June 1 of that season</span>}
            </div>
            <div className="pp-timeline-bars" style={{ gridTemplateColumns: `repeat(${span.length}, minmax(0, 1fr))` }}>
                {span.map((s) => {
                    const state = s.is_void ? 'void' : s.season === outSeason ? 'out' : s.is_now ? 'now'
                        : s.season < now ? 'paid' : 'future';
                    const label = { void: ' · VOID', out: ' · OUT', now: ' · NOW' }[state] || '';
                    let sub = formatDollars(s.cap_number);
                    if (state === 'paid') sub += ' · paid';
                    if (state === 'out') sub = `Cut saves ${formatDollars(s.cap_savings)}`;
                    if (state === 'void') sub = `${formatDollars(s.cap_number || (s.prorated_bonus || 0) + (s.option_bonus || 0))} bonus only`;
                    return (
                        <div className={`pp-tbar is-${state}`} key={s.season}>
                            <div className="pp-tbar-fill" style={{ height: `${Math.round(22 + ((s.cap_number || 0) / maxCap) * 112)}px` }} />
                            <span className="pp-tbar-year">{s.season}{label}</span>
                            <span className="pp-tbar-sub">{sub}</span>
                        </div>
                    );
                })}
            </div>
        </section>
    );
};

// Phones: the timeline becomes a list of what a release would do each season.
const ReleaseList = ({ span, now, firstCut, outSeason, reliable, source }) => (
    <section className="pp-card pp-release-list">
        <h3>{reliable ? 'If released before June 1' : 'Cap hit by season'}</h3>
        {span.filter((s) => s.season >= now).map((s) => {
            const isOut = s.season === outSeason;
            // March-August the current season can still be cut, so it gets an estimate too.
            const locked = s.is_now && s.season < firstCut;
            let detail;
            let value = null;
            if (s.is_void) detail = 'Bonus only, never played';
            else if (reliable && s.dead_money != null) {
                detail = `${formatDollars(s.dead_money)} dead`;
                value = formatDollars(s.cap_savings, { signed: true });
            } else detail = `${formatDollars(s.cap_number)} cap hit`;
            return (
                <div className={`pp-release-row${isOut ? ' is-out' : ''}${s.is_void ? ' is-void' : ''}`} key={s.season}>
                    <span className="pp-release-year">
                        {s.season}{s.is_now ? ' · NOW' : ''}{isOut ? ' · OUT' : s.is_void ? ' · VOID' : ''}
                    </span>
                    <span className="pp-release-detail">{detail}</span>
                    {value && <span className="pp-release-value">{value}</span>}
                    {locked && <span className="pp-release-note">in season</span>}
                </div>
            );
        })}
        {!reliable && <p className="pp-contract-note">Release costs for this contract: <OtcLink source={source}>see Over The Cap ↗</OtcLink></p>}
    </section>
);

const Tag = ({ tone, children }) => <span className={`pp-tag pp-tag--${tone}`}>{children}</span>;

const SeasonTable = ({ seasons, outSeason, reliable, showNote, compact, source }) => {
    const [showAll, setShowAll] = useState(false);
    const hasCurrent = seasons.some((s) => s.is_current_contract);
    const canToggle = hasCurrent && seasons.some((s) => !s.is_current_contract);
    const rows = showAll || !hasCurrent ? seasons : seasons.filter((s) => s.is_current_contract);
    const columns = [
        { key: 'cap', label: 'Cap hit', value: (s) => formatDollars(s.cap_number) },
        { key: 'cash', label: 'Cash', value: (s) => formatDollars(s.cash_paid) },
        !compact && { key: 'base', label: 'Base', value: (s) => formatDollars(s.base_salary) },
        !compact && { key: 'bonus', label: 'Bonus', value: (s) => formatDollars((s.prorated_bonus || 0) + (s.option_bonus || 0)) },
        !compact && { key: 'other', label: 'Other', value: (s) => formatDollars(s.other_bonuses) },
        { key: 'gtd', label: compact ? 'Gtd' : 'Guaranteed', value: (s) => formatDollars(s.guaranteed_salary) },
        reliable && { key: 'dead', label: compact ? 'Dead' : 'Dead if cut', value: (s) => formatDollars(s.dead_money) },
        reliable && {
            key: 'save', label: 'Savings', value: (s) => formatDollars(s.cap_savings, { signed: true }),
            className: (s) => (s.season === outSeason ? 'is-up' : s.cap_savings != null ? 'is-muted' : undefined),
        },
    ].filter(Boolean);

    return (
        <section className="pp-section">
            <div className="pp-card-head">
                <h3>Year by year</h3>
                {canToggle && (
                    <button type="button" className="pp-link-button" onClick={() => setShowAll((v) => !v)}>
                        {showAll ? 'Current contract only' : compact ? 'Full career' : 'Show full career'}
                    </button>
                )}
            </div>
            <div className="pp-table-wrap">
                <table className={`pp-table pp-contract-table${compact ? ' is-compact' : ''}`}>
                    <thead>
                        <tr>
                            <th scope="col" className="is-left">Season</th>
                            {columns.map((c) => <th scope="col" key={c.key}>{c.label}</th>)}
                        </tr>
                    </thead>
                    <tbody>
                        {rows.map((s) => {
                            const isOut = s.season === outSeason;
                            const rowClass = [s.is_now && 'is-now', isOut && 'is-out', s.is_void && 'is-void',
                                !s.is_current_contract && 'is-past'].filter(Boolean).join(' ');
                            return (
                                <tr key={s.season} className={rowClass || undefined}>
                                    <th scope="row" className="is-left">
                                        {s.season}
                                        {s.is_now && <Tag tone="now">NOW</Tag>}
                                        {isOut && <Tag tone="out">OUT</Tag>}
                                        {s.is_void && <Tag tone="void">VOID</Tag>}
                                    </th>
                                    {columns.map((c) => (
                                        <td key={c.key} className={c.className ? c.className(s) : undefined}>{c.value(s)}</td>
                                    ))}
                                </tr>
                            );
                        })}
                    </tbody>
                </table>
            </div>
            {showNote && (
                <p className="pp-contract-note">
                    This contract has several option bonuses, which our release estimate can’t handle reliably.
                    For dead money and cap savings, <OtcLink source={source}>see Over The Cap ↗</OtcLink>
                </p>
            )}
        </section>
    );
};

const statusTone = (status) => (status === 'Active' ? 'out' : 'void');

const History = ({ history, compact }) => (
    <section className="pp-section">
        <h3>Contract history</h3>
        {compact ? (
            <div className="pp-deal-cards">
                {history.map((c, i) => (
                    <div className="pp-card pp-deal-card" key={`${c.year_signed}-${c.team}-${i}`}>
                        <div className="pp-deal-card-head">
                            <span className="pp-deal-card-title">{[c.year_signed, c.team, dealType(c.type)].filter(Boolean).join(' · ')}</span>
                            {c.status && <Tag tone={statusTone(c.status)}>{c.status.toUpperCase()}</Tag>}
                        </div>
                        <span className="pp-deal-card-money">
                            {[c.years && plural(c.years, 'yr'), formatDollars(c.total_value), `${formatDollars(c.apy)}/yr`].filter(Boolean).join(' · ')}
                        </span>
                        <span className="pp-deal-card-sub">
                            {formatDollars(c.guaranteed)} guaranteed · {formatDollars(c.amount_earned)} earned
                            {c.percent_earned != null && ` (${Math.round(c.percent_earned * 100)}%)`}
                        </span>
                    </div>
                ))}
            </div>
        ) : (
            <div className="pp-table-wrap">
                <table className="pp-table">
                    <thead>
                        <tr>
                            <th scope="col" className="is-left">Signed</th>
                            <th scope="col" className="is-left">Team</th>
                            <th scope="col" className="is-left">Type</th>
                            <th scope="col">Yrs</th>
                            <th scope="col">Total</th>
                            <th scope="col">APY</th>
                            <th scope="col">Guaranteed</th>
                            <th scope="col">Earned</th>
                            <th scope="col" className="is-left">Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        {history.map((c, i) => (
                            <tr key={`${c.year_signed}-${c.team}-${i}`} className={c.status === 'Active' ? 'is-active' : undefined}>
                                <th scope="row" className="is-left">{c.year_signed ?? '—'}</th>
                                <td className="is-left is-teams">{c.team ?? '—'}</td>
                                <td className="is-left is-teams">{dealType(c.type) ?? '—'}</td>
                                <td>{c.years ?? '—'}</td>
                                <td>{formatDollars(c.total_value)}</td>
                                <td>{formatDollars(c.apy)}</td>
                                <td>{formatDollars(c.guaranteed)}</td>
                                <td>
                                    {formatDollars(c.amount_earned)}
                                    {c.percent_earned != null && <span className="pp-muted"> ({Math.round(c.percent_earned * 100)}%)</span>}
                                </td>
                                <td className="is-left">{c.status ? <Tag tone={statusTone(c.status)}>{c.status.toUpperCase()}</Tag> : '—'}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        )}
    </section>
);

/** NFL contract (Over The Cap via nflverse): current deal, timeline, year by year, history. */
const ContractTab = ({ profile, compact }) => {
    const contract = profile.contract;
    if (!contract) {
        return <p className="pp-empty">No NFL contract on record for this player.</p>;
    }
    const { current, seasons, history, source, current_season: now, first_cut_season: firstCut } = contract;
    const reliable = !!current?.estimates_reliable;
    const outSeason = current?.next_out?.season;
    const span = seasons.filter((s) => s.is_current_contract);

    return (
        <div className="pp-contract">
            {current
                ? <Summary current={current} firstCut={firstCut} source={source} />
                : <p className="pp-empty">No active NFL contract. Past contracts are below.</p>}
            {current && !current.has_season_data && (
                <p className="pp-card pp-contract-missing">
                    The year-by-year breakdown for this contract isn’t available yet. For cap hits by season,{' '}
                    <OtcLink source={source}>see Over The Cap ↗</OtcLink>
                </p>
            )}
            {span.length > 0 && (compact
                ? <ReleaseList span={span} now={now} firstCut={firstCut} outSeason={outSeason} reliable={reliable} source={source} />
                : <Timeline span={span} now={now} outSeason={outSeason} reliable={reliable} />)}
            {seasons.length > 0 && (
                <SeasonTable seasons={seasons} outSeason={outSeason} reliable={reliable}
                    showNote={!!current && !reliable} compact={compact} source={source} />
            )}
            {history.length > 0 && <History history={history} compact={compact} />}
            <div className="pp-contract-footer">
                <a href={source.url} target="_blank" rel="noopener noreferrer">Contract data from {source.name} via {source.via} ↗</a>
            </div>
        </div>
    );
};

export default ContractTab;

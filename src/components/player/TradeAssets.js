import React from 'react';
import PlayerLink from './PlayerLink';

const tagFor = (asset) => {
    if (asset.kind === 'player') return { text: asset.position || '—', cls: `pp-tag--${(asset.position || 'none').toLowerCase()}` };
    if (asset.kind === 'pick') return { text: 'PICK', cls: 'pp-tag--pick' };
    return { text: '$', cls: 'pp-tag--faab' };
};

const Asset = ({ asset }) => {
    const tag = tagFor(asset);
    let name;
    if (asset.kind !== 'player') {
        name = <span className="pp-asset-name">{asset.label}</span>;
    } else if (asset.is_subject) {
        name = <strong className="pp-asset-name is-subject">{asset.name}</strong>;
    } else {
        name = <PlayerLink sleeperId={asset.sleeper_id} className="pp-asset-name pp-asset-link">{asset.name}</PlayerLink>;
    }
    return (
        <li className="pp-asset">
            <span className={`pp-tag ${tag.cls}`}>{tag.text}</span>
            {name}
        </li>
    );
};

/**
 * Everything each team received in a trade.
 * layout="columns": one column per team (History). layout="rows": one row per team (Latest move).
 */
const TradeAssets = ({ sides, layout = 'columns' }) => (
    <div className={`pp-trade pp-trade--${layout}`}>
        {sides.map((side) => (
            <div className="pp-trade-side" key={side.team.roster_id ?? side.team.name}>
                <span className="pp-trade-team">{side.team.name} received</span>
                <ul className="pp-assets">
                    {side.received.length
                        ? side.received.map((asset, i) => <Asset key={i} asset={asset} />)
                        : <li className="pp-asset pp-asset--empty">Nothing</li>}
                </ul>
            </div>
        ))}
    </div>
);

export default TradeAssets;

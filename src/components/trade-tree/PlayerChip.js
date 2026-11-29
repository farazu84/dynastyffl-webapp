import React from 'react';
import PlayerLink from '../player/PlayerLink';

const PlayerChip = ({ player }) => {
    const posClass = player.position ? `player-chip-pos-${player.position.toLowerCase()}` : '';

    return (
        <span className="player-chip">
            {player.sleeper_id ? (
                <PlayerLink sleeperId={player.sleeper_id} className="player-chip-name player-chip-link">
                    {player.first_name} {player.last_name}
                </PlayerLink>
            ) : (
                <span className="player-chip-name">
                    {player.first_name} {player.last_name}
                </span>
            )}
            {player.position && (
                <span className={`player-chip-pos ${posClass}`}>
                    {player.position}
                </span>
            )}
        </span>
    );
};

PlayerChip.displayName = 'PlayerChip';

export default React.memo(PlayerChip);

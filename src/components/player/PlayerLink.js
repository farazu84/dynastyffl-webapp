import React from 'react';
import { Link, useLocation } from 'react-router-dom';

export const PLAYER_PARAM = 'player';

/**
 * Link that opens the player profile modal on top of the current page by setting
 * ?player=<sleeper_id>. Keeps the current path and other query params.
 */
const PlayerLink = ({ sleeperId, className, children }) => {
    const location = useLocation();
    const params = new URLSearchParams(location.search);
    params.set(PLAYER_PARAM, sleeperId);

    return (
        <Link to={{ pathname: location.pathname, search: `?${params.toString()}` }} className={className}>
            {children}
        </Link>
    );
};

export default PlayerLink;

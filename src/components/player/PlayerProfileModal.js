import React, { useEffect, useRef, useCallback } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import PlayerProfile from './PlayerProfile';
import { PLAYER_PARAM } from './PlayerLink';
import '../../styles/Player.css';

/**
 * Renders the player profile modal whenever the URL has ?player=<sleeper_id>.
 * Mounted once in App, inside the Router, so any page can open it via PlayerLink.
 */
const PlayerProfileModal = () => {
    const location = useLocation();
    const navigate = useNavigate();
    const closeRef = useRef(null);

    const params = new URLSearchParams(location.search);
    const sleeperId = params.get(PLAYER_PARAM);
    const isOpen = /^\d+$/.test(sleeperId || '');

    const close = useCallback(() => {
        const next = new URLSearchParams(location.search);
        next.delete(PLAYER_PARAM);
        const search = next.toString();
        navigate({ pathname: location.pathname, search: search ? `?${search}` : '' });
    }, [location.pathname, location.search, navigate]);

    useEffect(() => {
        if (!isOpen) return undefined;
        const onKey = (e) => { if (e.key === 'Escape') close(); };
        const previousOverflow = document.body.style.overflow;
        document.body.style.overflow = 'hidden';
        document.addEventListener('keydown', onKey);
        closeRef.current?.focus();
        return () => {
            document.body.style.overflow = previousOverflow;
            document.removeEventListener('keydown', onKey);
        };
    }, [isOpen, close]);

    if (!isOpen) return null;

    return (
        <div className="modal-overlay player-modal-overlay" onClick={close}>
            <div className="modal player-modal" role="dialog" aria-modal="true" aria-labelledby="player-modal-title"
                onClick={(e) => e.stopPropagation()}>
                <button ref={closeRef} type="button" className="modal-close player-modal-close"
                    aria-label="Close player profile" onClick={close}>✕</button>
                {/* Only the body scrolls, so the ✕ stays put while scrolling a long tab. */}
                <div className="player-modal-body">
                    <PlayerProfile key={sleeperId} sleeperId={sleeperId} titleId="player-modal-title" />
                </div>
            </div>
        </div>
    );
};

export default PlayerProfileModal;

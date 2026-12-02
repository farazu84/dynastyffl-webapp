import React, { useState, useEffect } from 'react';
import config from '../../config';
import { cachedFetch } from '../../utils/apiCache';
import ProfileHeader from './ProfileHeader';
import OverviewTab from './OverviewTab';
import ValueTab from './ValueTab';
import StatsTab from './StatsTab';
import HistoryTab from './HistoryTab';
import ContractTab from './ContractTab';

const COMPACT_QUERY = '(max-width: 600px)';

const TABS = [
    { key: 'overview', label: 'Overview' },
    { key: 'value', label: 'Value' },
    { key: 'stats', label: 'Stats' },
    { key: 'contract', label: 'Contract' },
    { key: 'history', label: 'History' },
];

const useIsCompact = () => {
    const [compact, setCompact] = useState(
        () => typeof window !== 'undefined' && !!window.matchMedia?.(COMPACT_QUERY).matches
    );
    useEffect(() => {
        const mq = window.matchMedia?.(COMPACT_QUERY);
        if (!mq) return undefined;
        const onChange = (e) => setCompact(e.matches);
        // Safari before 14 only has the older addListener / removeListener.
        if (mq.addEventListener) {
            mq.addEventListener('change', onChange);
            return () => mq.removeEventListener('change', onChange);
        }
        mq.addListener(onChange);
        return () => mq.removeListener(onChange);
    }, []);
    return compact;
};

/** Player profile: header + Overview / Value / Stats / Contract / History tabs. Rendered inside PlayerProfileModal. */
const PlayerProfile = ({ sleeperId, titleId }) => {
    const compact = useIsCompact();
    const [profile, setProfile] = useState(null);
    const [fetchError, setFetchError] = useState(null);
    const [isLoading, setIsLoading] = useState(true);
    const [tab, setTab] = useState('overview');

    useEffect(() => {
        let active = true;
        const fetchProfile = async () => {
            try {
                setIsLoading(true);
                setFetchError(null);
                const response = await cachedFetch(`${config.API_BASE_URL}/players/${sleeperId}/profile`);
                if (response.status === 404) throw new Error('Player not found');
                if (!response.ok) throw new Error(`API error: ${response.status}`);
                const body = await response.json();
                if (!body.success) throw new Error(body.error || 'Failed to load player');
                if (active) setProfile(body);
            } catch (error) {
                console.error('Player profile fetch error:', error);
                if (active) setFetchError(error.message);
            } finally {
                if (active) setIsLoading(false);
            }
        };
        fetchProfile();
        return () => { active = false; };
    }, [sleeperId]);

    if (isLoading) {
        return <div className="player-profile-status" id={titleId}>Loading player...</div>;
    }
    if (fetchError) {
        return <div className="player-profile-status is-error" id={titleId}>Couldn’t load this player: {fetchError}</div>;
    }

    const posClass = `pp--${(profile.player.position || 'none').toLowerCase()}`;

    return (
        <div className={`pp ${posClass}${compact ? ' pp--compact' : ''}`}>
            <ProfileHeader profile={profile} titleId={titleId} />

            <div className="pp-tabs" role="tablist" aria-label="Player profile sections">
                {TABS.map((t) => (
                    <button key={t.key} type="button" role="tab" id={`pp-tab-${t.key}`}
                        aria-selected={tab === t.key} aria-controls="pp-panel"
                        className={`pp-tab${tab === t.key ? ' is-active' : ''}`}
                        onClick={() => setTab(t.key)}>
                        {t.label}
                    </button>
                ))}
            </div>

            <div className="pp-panel" id="pp-panel" role="tabpanel" aria-labelledby={`pp-tab-${tab}`}>
                {tab === 'overview' && <OverviewTab profile={profile} />}
                {tab === 'value' && <ValueTab profile={profile} sleeperId={sleeperId} compact={compact} />}
                {tab === 'stats' && <StatsTab profile={profile} />}
                {tab === 'contract' && <ContractTab profile={profile} compact={compact} />}
                {tab === 'history' && <HistoryTab profile={profile} />}
            </div>
        </div>
    );
};

export default PlayerProfile;

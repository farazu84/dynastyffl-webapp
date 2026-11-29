import React from 'react';
import { Link } from 'react-router-dom';
import { formatHeight, seasonLabel, draftLine } from './profileFormat';

const TrophyIcon = () => (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
        strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M8 21h8" /><path d="M12 17v4" /><path d="M7 4h10v5a5 5 0 0 1-10 0z" />
        <path d="M17 5h3v2a3 3 0 0 1-3 3" /><path d="M7 5H4v2a3 3 0 0 0 3 3" />
    </svg>
);

const AlertIcon = () => (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"
        strokeLinecap="round" aria-hidden="true">
        <path d="M12 8v5" /><path d="M12 17h.01" />
        <path d="M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />
    </svg>
);

const ProfileHeader = ({ profile, titleId }) => {
    const { player, draft, titles } = profile;
    const height = formatHeight(player.height);
    const bio = [
        player.age != null ? `${player.age} y.o.` : null,
        [height, player.weight ? `${player.weight} lbs` : null].filter(Boolean).join(' '),
        player.college,
        seasonLabel(player.years_exp),
    ].filter(Boolean);
    const injury = player.injury;

    return (
        <div className="pp-header">
            <div className="pp-header-name">
                <h2 id={titleId}>{player.first_name} {player.last_name}</h2>
                <p className="pp-header-line">
                    <strong className="pp-pos">{player.position || '—'}</strong>
                    {player.number != null && <> · #{player.number}</>}
                    {' · '}{player.nfl_team || 'Free agent'}
                    {player.league_team_id && (
                        <> · <Link to={`/teams/${player.league_team_id}`} className="pp-team-link">{player.league_team}</Link></>
                    )}
                </p>
            </div>

            <p className="pp-bio">
                {bio.join(' · ')}
                {draft && <>{bio.length ? ' · ' : ''}<span className="pp-bio-draft">{draftLine(draft)}</span></>}
            </p>

            {(injury || titles.length > 0) && (
                <div className="pp-chips">
                    {injury && (
                        <span className="pp-chip pp-chip--injury">
                            <AlertIcon />
                            {[injury.status, injury.body_part, injury.practice && `${injury.practice} practice`]
                                .filter(Boolean).join(' · ')}
                        </span>
                    )}
                    {titles.map((t) => (
                        <span className="pp-chip pp-chip--title" key={t.year}>
                            <TrophyIcon />
                            {t.year} Champion · {t.team.name}
                        </span>
                    ))}
                </div>
            )}
        </div>
    );
};

export default ProfileHeader;

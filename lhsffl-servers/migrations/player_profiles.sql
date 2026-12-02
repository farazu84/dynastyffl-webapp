CREATE TABLE IF NOT EXISTS KtcPlayers (
    ktc_player_id INT unsigned NOT NULL,
    slug VARCHAR(128) NOT NULL,
    name VARCHAR(128) NOT NULL,
    position ENUM('QB', 'RB', 'WR', 'TE') NOT NULL,
    birthday DATE DEFAULT NULL,
    sleeper_id INT unsigned DEFAULT NULL,
    match_method ENUM('override', 'dynastyprocess', 'birthdate', 'name') DEFAULT NULL,
    last_seen DATE DEFAULT NULL,
    page_fetched_at DATETIME DEFAULT NULL,
    history_backfilled_at DATETIME DEFAULT NULL,
    PRIMARY KEY (ktc_player_id),
    INDEX idx_ktc_players_sleeper (sleeper_id)
);

CREATE TABLE IF NOT EXISTS PlayerValueHistory (
    player_value_history_id INT unsigned NOT NULL AUTO_INCREMENT,
    source ENUM('ktc', 'fantasycalc') NOT NULL,
    sleeper_id INT unsigned NOT NULL,
    date DATE NOT NULL,
    value INT NOT NULL,
    overall_rank SMALLINT unsigned DEFAULT NULL,
    positional_rank SMALLINT unsigned DEFAULT NULL,
    PRIMARY KEY (player_value_history_id),
    UNIQUE KEY uq_player_value_day (source, sleeper_id, date)
);

ALTER TABLE KtcPlayers
    MODIFY COLUMN match_method ENUM('override', 'dynastyprocess', 'birthdate', 'name') DEFAULT NULL;


ALTER TABLE SyncStatus
    MODIFY COLUMN sync_item ENUM(
        'teams', 'league_state', 'players', 'matchups', 'transactions',
        'playoffs', 'player_stats', 'draft_picks', 'backfill', 'player_values'
    ) NOT NULL;

ALTER TABLE PlayerWeeklyStats
    ADD COLUMN played BOOLEAN DEFAULT NULL AFTER is_starter;

-- NFL contracts (Over The Cap via nflverse), QB/RB/WR/TE/K. Money is whole dollars.
-- Both tables are fully replaced by the daily contracts sync.
CREATE TABLE IF NOT EXISTS PlayerContracts (
    player_contract_id INT unsigned NOT NULL AUTO_INCREMENT,
    sleeper_id INT unsigned NOT NULL,
    otc_id INT unsigned NOT NULL,
    otc_url VARCHAR(255) DEFAULT NULL,
    seq SMALLINT unsigned NOT NULL,
    team VARCHAR(64) DEFAULT NULL,
    contract_type ENUM('Drafted', 'UDFA', 'Extension', 'UFA', 'SFA', 'RFA', 'ERFA',
                       'Franchise', 'Transition', 'Practice', 'Other') DEFAULT NULL,
    status ENUM('Active', 'Expired', 'Extended', 'Terminated', 'June 1 Terminated', 'Traded',
                'Renegotiated', 'Elevated', 'Claimed', 'Reserve', 'Inactive', 'Retired',
                'Deceased') DEFAULT NULL,
    year_signed SMALLINT unsigned DEFAULT NULL,
    years SMALLINT unsigned DEFAULT NULL,
    total_value BIGINT DEFAULT NULL,
    apy BIGINT DEFAULT NULL,
    apy_cap_pct FLOAT DEFAULT NULL,
    guaranteed BIGINT DEFAULT NULL,
    amount_earned BIGINT DEFAULT NULL,
    percent_earned FLOAT DEFAULT NULL,
    PRIMARY KEY (player_contract_id),
    UNIQUE KEY uq_player_contract_seq (sleeper_id, seq)
);

CREATE TABLE IF NOT EXISTS PlayerContractYears (
    player_contract_year_id INT unsigned NOT NULL AUTO_INCREMENT,
    sleeper_id INT unsigned NOT NULL,
    season SMALLINT unsigned NOT NULL,
    team VARCHAR(64) DEFAULT NULL,
    base_salary BIGINT DEFAULT NULL,
    prorated_bonus BIGINT DEFAULT NULL,
    option_bonus BIGINT DEFAULT NULL,
    roster_bonus BIGINT DEFAULT NULL,
    workout_bonus BIGINT DEFAULT NULL,
    per_game_roster_bonus BIGINT DEFAULT NULL,
    other_bonus BIGINT DEFAULT NULL,
    guaranteed_salary BIGINT DEFAULT NULL,
    cap_number BIGINT DEFAULT NULL,
    cap_percent FLOAT DEFAULT NULL,
    cash_paid BIGINT DEFAULT NULL,
    PRIMARY KEY (player_contract_year_id),
    UNIQUE KEY uq_player_contract_season (sleeper_id, season)
);

ALTER TABLE SyncStatus
    MODIFY COLUMN sync_item ENUM(
        'teams', 'league_state', 'players', 'matchups', 'transactions',
        'playoffs', 'player_stats', 'draft_picks', 'backfill', 'player_values', 'contracts'
    ) NOT NULL;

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

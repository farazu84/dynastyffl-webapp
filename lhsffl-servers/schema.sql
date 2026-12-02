CREATE TABLE Users (
    user_id INT unsigned NOT NULL AUTO_INCREMENT,
    user_name VARCHAR(64) NOT NULL,
    first_name VARCHAR(64) NOT NULL DEFAULT '',
    last_name VARCHAR(64) NOT NULL DEFAULT '',
    sleeper_user_id BIGINT unsigned DEFAULT NULL,
    email VARCHAR(255) UNIQUE DEFAULT NULL,
    google_id VARCHAR(255) UNIQUE DEFAULT NULL,
    password VARCHAR(256) NULL DEFAULT NULL,
    admin tinyint(4) NOT NULL DEFAULT '0',
    team_owner tinyint(4) NOT NULL DEFAULT '0',
    PRIMARY KEY (user_id)
);

CREATE TABLE Teams (
    team_id INT unsigned NOT NULL AUTO_INCREMENT,
    team_name VARCHAR(128) NOT NULL DEFAULT '',
    championships INT unsigned NOT NULL DEFAULT 0,
    sleeper_roster_id INT unsigned NOT NULL,
    PRIMARY KEY (team_id)
)

CREATE TABLE TeamOwners (
    team_owner_id INT unsigned NOT NULL AUTO_INCREMENT,
    user_id INT unsigned NOT NULL,
    sleeper_user_id BIGINT unsigned DEFAULT NULL,
    team_id INT unsigned NOT NULL,
    primary_owner tinyint(4) NOT NULL DEFAULT '1',
    PRIMARY KEY (team_owner_id)
)

CREATE TABLE Players (
    player_id INT unsigned NOT NULL AUTO_INCREMENT,
    first_name VARCHAR(64) NOT NULL,
    last_name VARCHAR(64) NOT NULL,
    birth_date VARCHAR(64) DEFAULT NULL,
    team_id INT unsigned DEFAULT NULL,
    nfl_team VARCHAR(64) DEFAULT NULL,
    college VARCHAR(64) DEFAULT NULL,
    sleeper_id INT unsigned NOT NULL,
    years_exp INT unsigned DEFAULT 0,
    position ENUM('QB', 'RB', 'WR', 'TE', 'K') DEFAULT NULL,
    age INT unsigned DEFAULT NULL,
    player_number INT unsigned DEFAULT NULL,
    taxi tinyint(4) NOT NULL DEFAULT '0',
    starter tinyint(4) NOT NULL DEFAULT '0',
    height VARCHAR(10) DEFAULT NULL,
    weight INT unsigned DEFAULT NULL,
    high_school VARCHAR(128) DEFAULT NULL,
    status ENUM('Active', 'Inactive', 'Practice Squad', 'Injured Reserve') DEFAULT NULL,
    active BOOLEAN DEFAULT NULL,
    depth_chart_order INT DEFAULT NULL,
    injury_status VARCHAR(64) DEFAULT NULL,
    injury_body_part VARCHAR(64) DEFAULT NULL,
    injury_start_date DATE DEFAULT NULL,
    practice_participation VARCHAR(32) DEFAULT NULL,
    espn_id BIGINT DEFAULT NULL,
    yahoo_id BIGINT DEFAULT NULL,
    fantasy_data_id BIGINT DEFAULT NULL,
    rotowire_id BIGINT DEFAULT NULL,
    rotoworld_id BIGINT DEFAULT NULL,
    sportradar_id VARCHAR(64) DEFAULT NULL,
    stats_id BIGINT DEFAULT NULL,
    gsis_id VARCHAR(32) DEFAULT NULL,
    oddsjam_id BIGINT DEFAULT NULL,
    pandascore_id BIGINT DEFAULT NULL,
    opta_id BIGINT DEFAULT NULL,
    swish_id BIGINT DEFAULT NULL,
    PRIMARY KEY (player_id)
)

CREATE TABLE Articles (
    article_id INT unsigned NOT NULL AUTO_INCREMENT,
    article_type ENUM('power_ranking', 'team_analysis', 'rumors', 'trade_analysis', 'injury', 'matchup_analysis', 'matchup_breakdown') DEFAULT NULL,
    author VARCHAR(128) DEFAULT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    thumbnail VARCHAR(128) NOT NULL,
    creation_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    published BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (article_id)
)

CREATE TABLE ArticleTeams (
    article_team_id INT unsigned NOT NULL AUTO_INCREMENT,
    article_id INT unsigned NOT NULL,
    team_id INT unsigned NOT NULL,
    PRIMARY KEY (article_team_id)
)

CREATE TABLE Matchups (
    matchup_id INT unsigned NOT NULL AUTO_INCREMENT,
    year INT NOT NULL,
    week INT NOT NULL, 
    sleeper_matchup_id INT NOT NULL,
    sleeper_roster_id INT NOT NULL,
    opponent_sleeper_roster_id INT NOT NULL,
    points_for FLOAT NOT NULL DEFAULT 0,
    points_against FLOAT NOT NULL DEFAULT 0,
    completed BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (matchup_id),
    UNIQUE KEY uq_matchup (year, week, sleeper_roster_id)
)

CREATE TABLE LeagueState (
    league_state_id INT unsigned NOT NULL AUTO_INCREMENT,
    year INT NOT NULL,
    week INT NOT NULL,
    current BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (league_state_id)
)

CREATE TABLE TeamRecords (
    team_record_id INT unsigned NOT NULL AUTO_INCREMENT,
    team_id INT unsigned NOT NULL,
    year INT NOT NULL,
    wins INT NOT NULL,
    losses INT NOT NULL,
    points_for FLOAT NOT NULL,
    points_against FLOAT NOT NULL,
    PRIMARY KEY (team_record_id)
)

CREATE TABLE SyncStatus (
    sync_status_id INT unsigned NOT NULL AUTO_INCREMENT,
    sync_item ENUM('teams', 'league_state', 'players', 'matchups', 'transactions', 'playoffs', 'player_stats', 'draft_picks', 'backfill', 'player_values', 'contracts') NOT NULL,
    timestamp DATETIME NOT NULL,
    success BOOLEAN NOT NULL,
    error TEXT DEFAULT NULL,
    PRIMARY KEY (sync_status_id)
)

CREATE TABLE Transactions (
    transaction_id INT unsigned NOT NULL AUTO_INCREMENT,
    sleeper_transaction_id BIGINT unsigned NOT NULL UNIQUE,
    year INT NOT NULL,
    week INT NOT NULL,
    type ENUM('trade', 'waiver', 'free_agent', 'expansion') NOT NULL,
    status VARCHAR(32) NOT NULL,
    creator_sleeper_user_id BIGINT unsigned DEFAULT NULL,
    sleeper_league_id BIGINT unsigned NOT NULL,
    waiver_priority INT DEFAULT NULL,
    created_at DATETIME DEFAULT NULL,
    status_updated_at DATETIME DEFAULT NULL,
    PRIMARY KEY (transaction_id)
)

CREATE TABLE TransactionPlayers (
    transaction_player_id INT unsigned NOT NULL AUTO_INCREMENT,
    transaction_id INT unsigned NOT NULL,
    player_sleeper_id INT NOT NULL,
    sleeper_roster_id INT NOT NULL,
    action ENUM('add', 'drop') NOT NULL,
    PRIMARY KEY (transaction_player_id),
    FOREIGN KEY (transaction_id) REFERENCES Transactions(transaction_id),
    INDEX ix_txn_players_txn_id (transaction_id),
    INDEX ix_txn_players_player_id (player_sleeper_id)
)

CREATE TABLE TransactionRosters (
    transaction_roster_id INT unsigned NOT NULL AUTO_INCREMENT,
    transaction_id INT unsigned NOT NULL,
    sleeper_roster_id INT NOT NULL,
    is_consenter BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (transaction_roster_id),
    FOREIGN KEY (transaction_id) REFERENCES Transactions(transaction_id),
    INDEX ix_txn_rosters_txn_id (transaction_id),
    INDEX ix_txn_rosters_roster_id (sleeper_roster_id)
)

CREATE TABLE TransactionDraftPicks (
    transaction_draft_pick_id INT unsigned NOT NULL AUTO_INCREMENT,
    transaction_id INT unsigned NOT NULL,
    season INT NOT NULL,
    round INT NOT NULL,
    roster_id INT NOT NULL,
    owner_id INT DEFAULT NULL,
    previous_owner_id INT DEFAULT NULL,
    PRIMARY KEY (transaction_draft_pick_id),
    FOREIGN KEY (transaction_id) REFERENCES Transactions(transaction_id),
    INDEX ix_txn_draft_picks_txn_id (transaction_id)
)

CREATE TABLE TransactionWaiverBudget (
    transaction_waiver_budget_id INT unsigned NOT NULL AUTO_INCREMENT,
    transaction_id INT unsigned NOT NULL,
    sleeper_roster_id INT NOT NULL,
    amount INT NOT NULL,
    PRIMARY KEY (transaction_waiver_budget_id),
    FOREIGN KEY (transaction_id) REFERENCES Transactions(transaction_id)
)

CREATE TABLE BiddingWindow (
    bidding_window_id INT unsigned NOT NULL AUTO_INCREMENT,
    year INT NOT NULL UNIQUE,
    opens_at DATETIME NOT NULL,
    closes_at DATETIME NOT NULL,
    processed BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (bidding_window_id)
)

CREATE TABLE BidBudget (
    bid_budget_id INT unsigned NOT NULL AUTO_INCREMENT,
    team_id INT unsigned NOT NULL,
    year INT NOT NULL,
    starting_balance DECIMAL(7,2) NOT NULL DEFAULT 100.00,
    waiver_order INT NOT NULL,
    PRIMARY KEY (bid_budget_id),
    UNIQUE KEY uq_bid_budget_team_year (team_id, year),
    FOREIGN KEY (team_id) REFERENCES Teams(team_id)
)

CREATE TABLE UDFABids (
    bid_id INT unsigned NOT NULL AUTO_INCREMENT,
    bid_budget_id INT unsigned NOT NULL,
    team_id INT unsigned NOT NULL,
    player_sleeper_id INT NOT NULL,
    year INT NOT NULL,
    amount DECIMAL(7,2) NOT NULL,
    status ENUM('pending', 'won', 'lost') NOT NULL DEFAULT 'pending',
    placed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (bid_id),
    UNIQUE KEY uq_udfa_bid_team_player_year (team_id, player_sleeper_id, year),
    FOREIGN KEY (bid_budget_id) REFERENCES BidBudget(bid_budget_id),
    FOREIGN KEY (team_id) REFERENCES Teams(team_id)
)

CREATE TABLE DraftPicks (
    draft_pick_id INT unsigned NOT NULL AUTO_INCREMENT,
    season INT NOT NULL,
    round INT NOT NULL,
    pick_no INT NOT NULL,
    draft_slot INT NOT NULL,
    drafting_roster_id INT NOT NULL,
    original_roster_id INT DEFAULT NULL,
    player_sleeper_id INT NOT NULL,
    sleeper_draft_id BIGINT unsigned NOT NULL,
    type ENUM('startup', 'rookie', 'expansion') NOT NULL,
    PRIMARY KEY (draft_pick_id),
    INDEX ix_draft_picks_lookup (season, round, original_roster_id, type)
)

CREATE TABLE PlayoffMatchups (
    playoff_matchup_id INT unsigned NOT NULL AUTO_INCREMENT,
    year INT NOT NULL,
    round INT NOT NULL,
    bracket ENUM('winners', 'losers') NOT NULL,
    sleeper_matchup_id INT NOT NULL,
    sleeper_roster_id INT DEFAULT NULL,
    opponent_sleeper_roster_id INT DEFAULT NULL,
    winner_sleeper_roster_id INT DEFAULT NULL,
    loser_sleeper_roster_id INT DEFAULT NULL,
    placement INT DEFAULT NULL,
    PRIMARY KEY (playoff_matchup_id),
    UNIQUE KEY uq_playoff_matchup (year, bracket, sleeper_matchup_id),
    INDEX idx_playoff_matchups_year_bracket (year, bracket)
)

CREATE TABLE PlayerWeeklyStats (
    player_weekly_stat_id INT unsigned NOT NULL AUTO_INCREMENT,
    year INT NOT NULL,
    week INT NOT NULL,
    sleeper_roster_id INT NOT NULL,
    player_sleeper_id INT NOT NULL,
    points FLOAT NOT NULL DEFAULT 0,
    is_starter BOOLEAN NOT NULL DEFAULT FALSE,
    played BOOLEAN DEFAULT NULL,
    PRIMARY KEY (player_weekly_stat_id),
    UNIQUE KEY uq_player_week (year, week, sleeper_roster_id, player_sleeper_id),
    INDEX idx_player_weekly_player (player_sleeper_id),
    INDEX idx_player_weekly_roster_year_week (sleeper_roster_id, year, week)
)

CREATE TABLE KtcPlayers (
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
)

CREATE TABLE PlayerValueHistory (
    player_value_history_id INT unsigned NOT NULL AUTO_INCREMENT,
    source ENUM('ktc', 'fantasycalc') NOT NULL,
    sleeper_id INT unsigned NOT NULL,
    date DATE NOT NULL,
    value INT NOT NULL,
    overall_rank SMALLINT unsigned DEFAULT NULL,
    positional_rank SMALLINT unsigned DEFAULT NULL,
    PRIMARY KEY (player_value_history_id),
    UNIQUE KEY uq_player_value_day (source, sleeper_id, date)
)

CREATE TABLE PlayerContracts (
    player_contract_id INT unsigned NOT NULL AUTO_INCREMENT,
    sleeper_id INT unsigned NOT NULL,
    otc_id INT unsigned NOT NULL,
    otc_url VARCHAR(255) DEFAULT NULL,
    seq SMALLINT unsigned NOT NULL,
    team VARCHAR(64) DEFAULT NULL,
    contract_type ENUM('Drafted', 'UDFA', 'Extension', 'UFA', 'SFA', 'RFA', 'ERFA', 'Franchise', 'Transition', 'Practice', 'Other') DEFAULT NULL,
    status ENUM('Active', 'Expired', 'Extended', 'Terminated', 'June 1 Terminated', 'Traded', 'Renegotiated', 'Elevated', 'Claimed', 'Reserve', 'Inactive', 'Retired', 'Deceased') DEFAULT NULL,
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
)

CREATE TABLE PlayerContractYears (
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
)

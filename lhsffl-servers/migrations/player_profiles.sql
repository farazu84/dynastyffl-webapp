-- [player-profiles] 2026-11-28: Everything the player profile release needs, in one file.
--
--   1. KtcPlayers + PlayerValueHistory  (KTC / FantasyCalc dynasty values)
--   2. SyncStatus gets the 'player_values' sync item
--   3. PlayerWeeklyStats.played          (did he actually play an NFL game that week)
--
-- Run this BEFORE deploying the code: the app reads PlayerWeeklyStats.played on every
-- weekly-stats query and will error until the column exists.
--
-- Sections 1 and 2 are safe to re-run. Section 3 is not (MySQL has no
-- ADD COLUMN IF NOT EXISTS); if it was already applied you'll get "Duplicate column
-- name 'played'", which is harmless since it is the last statement.
--
-- After running: Admin -> Backfill "Player stats" (all seasons) to fill `played`,
-- then Admin -> Backfill "KTC value history".


-- 1. Player value history ---------------------------------------------------------------
-- KtcPlayers holds KTC's own player list and how each one was matched to a Sleeper player.
-- PlayerValueHistory holds one row per (source, player, day), keyed by sleeper_id so every
-- source shares one key. The UNIQUE natural key lets the backfill and daily sync upsert
-- without ever duplicating rows.

CREATE TABLE IF NOT EXISTS KtcPlayers (
    ktc_player_id INT unsigned NOT NULL,
    slug VARCHAR(128) NOT NULL,
    name VARCHAR(128) NOT NULL,
    position ENUM('QB', 'RB', 'WR', 'TE') NOT NULL,
    birthday DATE DEFAULT NULL,
    sleeper_id INT unsigned DEFAULT NULL,
    match_method ENUM('override', 'dynastyprocess', 'birthdate', 'name') DEFAULT NULL,
    last_seen DATE DEFAULT NULL,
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

-- For databases created from an earlier draft of this migration (before the 'name'
-- matching step). A no-op otherwise.
ALTER TABLE KtcPlayers
    MODIFY COLUMN match_method ENUM('override', 'dynastyprocess', 'birthdate', 'name') DEFAULT NULL;


-- 2. Sync audit log --------------------------------------------------------------------

ALTER TABLE SyncStatus
    MODIFY COLUMN sync_item ENUM(
        'teams', 'league_state', 'players', 'matchups', 'transactions',
        'playoffs', 'player_stats', 'draft_picks', 'backfill', 'player_values'
    ) NOT NULL;


-- 3. Games actually played -------------------------------------------------------------
-- PlayerWeeklyStats has a row for every week a player was on a league roster, including
-- byes, injuries and inactive weeks (scored 0). `played` comes from Sleeper's weekly NFL
-- stats (gp > 0) so games played, PPG and points per start only count real games.
-- NULL = not known yet (filled by the player_stats sync / backfill).

ALTER TABLE PlayerWeeklyStats
    ADD COLUMN played BOOLEAN DEFAULT NULL AFTER is_starter;

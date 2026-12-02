from app import db


class KtcPlayers(db.Model):
    """KeepTradeCut's player list and how each KTC player maps to a Sleeper player."""
    __tablename__ = 'KtcPlayers'
    __table_args__ = (
        db.Index('idx_ktc_players_sleeper', 'sleeper_id'),
    )

    # KTC's own id: the trailing number in the player slug (e.g. "ja-marr-chase-1004").
    ktc_player_id = db.Column(db.Integer(), primary_key=True, autoincrement=False)

    slug = db.Column(db.String(128), nullable=False)

    name = db.Column(db.String(128), nullable=False)

    position = db.Column(db.Enum('QB', 'RB', 'WR', 'TE'), nullable=False)

    # Only fetched when the birthday + position matching step needs it.
    birthday = db.Column(db.Date(), nullable=True)

    # NULL means unmatched.
    sleeper_id = db.Column(db.Integer(), nullable=True)

    match_method = db.Column(db.Enum('override', 'dynastyprocess', 'birthdate', 'name'), nullable=True)

    # Last day this player appeared on KTC's rankings pages.
    last_seen = db.Column(db.Date(), nullable=True)

    # Last time the player's KTC page was fetched (birthday lookup or history backfill),
    # successful or not. Orders the daily queues so failing pages don't block the rest.
    page_fetched_at = db.Column(db.DateTime(), nullable=True)

    # NULL means the full value history still needs to be backfilled.
    history_backfilled_at = db.Column(db.DateTime(), nullable=True)

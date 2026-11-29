from app import db


class PlayerValueHistory(db.Model):
    """One trade value per (source, player, day). Keyed by sleeper_id so all sources share a key."""
    __tablename__ = 'PlayerValueHistory'
    __table_args__ = (
        db.UniqueConstraint('source', 'sleeper_id', 'date', name='uq_player_value_day'),
    )

    player_value_history_id = db.Column(db.Integer(), primary_key=True, autoincrement=True)

    source = db.Column(db.Enum('ktc', 'fantasycalc'), nullable=False)

    sleeper_id = db.Column(db.Integer(), nullable=False)

    date = db.Column(db.Date(), nullable=False)

    value = db.Column(db.Integer(), nullable=False)

    overall_rank = db.Column(db.SmallInteger(), nullable=True)

    positional_rank = db.Column(db.SmallInteger(), nullable=True)

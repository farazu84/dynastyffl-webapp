from app import db

# NFL contracts from Over The Cap (via nflverse). Money columns are whole dollars.
# Both tables are fully replaced by each daily contracts sync (app/logic/contracts/sync.py).

# Allowed values, shared with the sync: anything else is stored as NULL and logged.
CONTRACT_TYPES = ('Drafted', 'UDFA', 'Extension', 'UFA', 'SFA', 'RFA', 'ERFA',
                  'Franchise', 'Transition', 'Practice', 'Other')
CONTRACT_STATUSES = ('Active', 'Expired', 'Extended', 'Terminated', 'June 1 Terminated', 'Traded',
                     'Renegotiated', 'Elevated', 'Claimed', 'Reserve', 'Inactive', 'Retired',
                     'Deceased')


class PlayerContracts(db.Model):
    """One deal in a player's NFL contract history (rookie deal, extension, FA signing...)."""
    __tablename__ = 'PlayerContracts'
    __table_args__ = (
        db.UniqueConstraint('sleeper_id', 'seq', name='uq_player_contract_seq'),
    )

    player_contract_id = db.Column(db.Integer(), primary_key=True, autoincrement=True)
    sleeper_id = db.Column(db.Integer(), nullable=False)
    otc_id = db.Column(db.Integer(), nullable=False)
    otc_url = db.Column(db.String(255), nullable=True)
    # Position in the player's OTC contract history, oldest = 0.
    seq = db.Column(db.SmallInteger(), nullable=False)
    # OTC team nickname ("Vikings"), compared with PlayerContractYears.team.
    team = db.Column(db.String(64), nullable=True)
    contract_type = db.Column(db.Enum(*CONTRACT_TYPES, name='contract_type'), nullable=True)
    status = db.Column(db.Enum(*CONTRACT_STATUSES, name='contract_status'), nullable=True)
    year_signed = db.Column(db.SmallInteger(), nullable=True)
    years = db.Column(db.SmallInteger(), nullable=True)
    total_value = db.Column(db.BigInteger(), nullable=True)
    apy = db.Column(db.BigInteger(), nullable=True)
    apy_cap_pct = db.Column(db.Float(), nullable=True)
    # Total guarantee; OTC's data has no full vs. injury-only split.
    guaranteed = db.Column(db.BigInteger(), nullable=True)
    amount_earned = db.Column(db.BigInteger(), nullable=True)
    percent_earned = db.Column(db.Float(), nullable=True)


class PlayerContractYears(db.Model):
    """A player's cap and cash breakdown for one season, across his whole career."""
    __tablename__ = 'PlayerContractYears'
    __table_args__ = (
        db.UniqueConstraint('sleeper_id', 'season', name='uq_player_contract_season'),
    )

    player_contract_year_id = db.Column(db.Integer(), primary_key=True, autoincrement=True)
    sleeper_id = db.Column(db.Integer(), nullable=False)
    season = db.Column(db.SmallInteger(), nullable=False)
    team = db.Column(db.String(64), nullable=True)
    # Void years carry placeholder base salaries ($99M etc.); never shown for them.
    base_salary = db.Column(db.BigInteger(), nullable=True)
    prorated_bonus = db.Column(db.BigInteger(), nullable=True)
    option_bonus = db.Column(db.BigInteger(), nullable=True)
    roster_bonus = db.Column(db.BigInteger(), nullable=True)
    workout_bonus = db.Column(db.BigInteger(), nullable=True)
    per_game_roster_bonus = db.Column(db.BigInteger(), nullable=True)
    other_bonus = db.Column(db.BigInteger(), nullable=True)
    guaranteed_salary = db.Column(db.BigInteger(), nullable=True)
    cap_number = db.Column(db.BigInteger(), nullable=True)
    cap_percent = db.Column(db.Float(), nullable=True)
    cash_paid = db.Column(db.BigInteger(), nullable=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

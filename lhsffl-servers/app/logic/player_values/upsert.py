"""Bulk upsert into PlayerValueHistory on the UNIQUE (source, sleeper_id, date) key.

MySQL in production, SQLite in tests, so the statement is built for whichever is live.
"""
from app import db
from app.models.player_value_history import PlayerValueHistory

CHUNK_SIZE = 1000
_UPDATE_COLUMNS = ('value', 'overall_rank', 'positional_rank')


def _upsert_statement():
    table = PlayerValueHistory.__table__
    dialect = db.engine.dialect.name
    if dialect == 'mysql':
        from sqlalchemy.dialects.mysql import insert
        stmt = insert(table)
        return stmt.on_duplicate_key_update({c: stmt.inserted[c] for c in _UPDATE_COLUMNS})
    if dialect == 'sqlite':
        from sqlalchemy.dialects.sqlite import insert
        stmt = insert(table)
        return stmt.on_conflict_do_update(
            index_elements=['source', 'sleeper_id', 'date'],
            set_={c: stmt.excluded[c] for c in _UPDATE_COLUMNS},
        )
    raise RuntimeError(f'Unsupported database dialect for value upsert: {dialect}')


def upsert_values(rows):
    """Insert or update value rows (dicts with source, sleeper_id, date, value,
    overall_rank, positional_rank). Commits. Returns the number of rows sent."""
    if not rows:
        return 0
    stmt = _upsert_statement()
    for i in range(0, len(rows), CHUNK_SIZE):
        db.session.execute(stmt, rows[i:i + CHUNK_SIZE])
    db.session.commit()
    return len(rows)

"""SQLite persistence. Single file, zero setup: right for a single-user local app.

See ADR 0004 for why this is plain ``sqlite3`` with SQL migrations instead of
an ORM.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from importlib import resources
from pathlib import Path

from conversa.domain.conversation import Correction, Message, Role, Session, SessionSummary
from conversa.domain.srs import ReviewCard
from conversa.ports import CategoryCount, NotFoundError


class SqliteRepository:
    def __init__(self, path: Path | str) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # One connection shared across FastAPI's threadpool, guarded by a lock.
        # Local single-user app: contention is not a concern; correctness is.
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._lock = threading.RLock()
        self.migrate()

    def close(self) -> None:
        self._conn.close()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock, self._conn:
            yield self._conn

    # --- migrations ---------------------------------------------------------------

    def migrate(self) -> list[str]:
        """Apply pending ``migrations/NNNN_*.sql`` files in order. Idempotent."""
        with self._tx() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
            applied = {r[0] for r in db.execute("SELECT version FROM schema_migrations")}
        files = sorted(
            (
                f
                for f in resources.files("conversa.adapters").joinpath("migrations").iterdir()
                if f.name.endswith(".sql")
            ),
            key=lambda f: f.name,
        )
        newly_applied = []
        for f in files:
            version = f.name.split("_", 1)[0]
            if version in applied:
                continue
            with self._lock:
                self._conn.executescript(
                    "BEGIN;\n" + f.read_text("utf-8") + "\n"
                    f"INSERT INTO schema_migrations VALUES ('{version}', datetime('now'));\n"
                    "COMMIT;"
                )
            newly_applied.append(version)
        return newly_applied

    # --- sessions -----------------------------------------------------------------

    def add_session(self, session: Session) -> None:
        with self._tx() as db:
            db.execute(
                "INSERT INTO sessions (id, scenario_id, level, created_at, ended_at, summary) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                _session_row(session),
            )

    def update_session(self, session: Session) -> None:
        with self._tx() as db:
            db.execute(
                "UPDATE sessions SET scenario_id=?, level=?, created_at=?, ended_at=?, summary=? "
                "WHERE id=?",
                (*_session_row(session)[1:], session.id),
            )

    def get_session(self, session_id: str) -> Session:
        with self._lock:
            row = self._conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"session '{session_id}' not found")
        return _session(row)

    def list_sessions(self, limit: int = 20) -> list[Session]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM sessions ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [_session(r) for r in rows]

    def count_sessions(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0])

    # --- messages -----------------------------------------------------------------

    def add_message(self, message: Message) -> None:
        with self._tx() as db:
            db.execute(
                "INSERT INTO messages (id, session_id, role, content, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    message.id,
                    message.session_id,
                    message.role.value,
                    message.content,
                    message.created_at.isoformat(),
                ),
            )

    def list_messages(self, session_id: str) -> list[Message]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM messages WHERE session_id=? ORDER BY created_at, rowid",
                (session_id,),
            ).fetchall()
        return [
            Message(
                id=r["id"],
                session_id=r["session_id"],
                role=Role(r["role"]),
                content=r["content"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]

    def count_user_messages(self) -> int:
        with self._lock:
            return int(
                self._conn.execute("SELECT COUNT(*) FROM messages WHERE role='user'").fetchone()[0]
            )

    def count_corrections(self) -> tuple[int, int]:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(is_correct), 0) FROM corrections"
            ).fetchone()
        return int(row[0]), int(row[1])

    # --- corrections ----------------------------------------------------------------

    def save_correction(self, correction: Correction) -> None:
        with self._tx() as db:
            db.execute(
                "INSERT OR REPLACE INTO corrections (message_id, is_correct, payload) "
                "VALUES (?, ?, ?)",
                (correction.message_id, int(correction.is_correct), correction.model_dump_json()),
            )
            db.execute("DELETE FROM correction_issues WHERE message_id=?", (correction.message_id,))
            db.executemany(
                "INSERT INTO correction_issues (message_id, category) VALUES (?, ?)",
                [(correction.message_id, i.category) for i in correction.issues],
            )

    def list_corrections(self, session_id: str) -> list[Correction]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT c.payload FROM corrections c JOIN messages m ON m.id = c.message_id "
                "WHERE m.session_id=? ORDER BY m.created_at, m.rowid",
                (session_id,),
            ).fetchall()
        return [Correction.model_validate_json(r["payload"]) for r in rows]

    def error_counts(self) -> list[CategoryCount]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT category, COUNT(*) AS n FROM correction_issues "
                "GROUP BY category ORDER BY n DESC, category"
            ).fetchall()
        return [CategoryCount(category=r["category"], count=int(r["n"])) for r in rows]

    # --- review cards -----------------------------------------------------------------

    def add_card(self, card: ReviewCard) -> None:
        with self._tx() as db:
            db.execute(
                "INSERT INTO review_cards (id, message_id, due_at, payload) VALUES (?, ?, ?, ?)",
                (card.id, card.message_id, card.due_at.isoformat(), card.model_dump_json()),
            )

    def update_card(self, card: ReviewCard) -> None:
        with self._tx() as db:
            cur = db.execute(
                "UPDATE review_cards SET due_at=?, payload=? WHERE id=?",
                (card.due_at.isoformat(), card.model_dump_json(), card.id),
            )
        if cur.rowcount == 0:
            raise NotFoundError(f"card '{card.id}' not found")

    def get_card(self, card_id: str) -> ReviewCard:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM review_cards WHERE id=?", (card_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"card '{card_id}' not found")
        return ReviewCard.model_validate_json(row["payload"])

    def due_cards(self, now: datetime, limit: int = 20) -> list[ReviewCard]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT payload FROM review_cards WHERE due_at <= ? ORDER BY due_at LIMIT ?",
                (now.isoformat(), limit),
            ).fetchall()
        return [ReviewCard.model_validate_json(r["payload"]) for r in rows]

    def count_due_cards(self, now: datetime) -> int:
        with self._lock:
            return int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM review_cards WHERE due_at <= ?", (now.isoformat(),)
                ).fetchone()[0]
            )

    def count_cards(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM review_cards").fetchone()[0])


def _session_row(s: Session) -> tuple[str, str, str, str, str | None, str | None]:
    return (
        s.id,
        s.scenario_id,
        s.level.value,
        s.created_at.isoformat(),
        s.ended_at.isoformat() if s.ended_at else None,
        s.summary.model_dump_json() if s.summary else None,
    )


def _session(row: sqlite3.Row) -> Session:
    return Session(
        id=row["id"],
        scenario_id=row["scenario_id"],
        level=row["level"],
        created_at=datetime.fromisoformat(row["created_at"]),
        ended_at=datetime.fromisoformat(row["ended_at"]) if row["ended_at"] else None,
        summary=SessionSummary.model_validate_json(row["summary"]) if row["summary"] else None,
    )

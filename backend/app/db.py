from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from app.config import DB_PATH


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


@contextmanager
def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _has_column(conn: sqlite3.Connection, table: str, column: str) -> bool:
    return any(r["name"] == column for r in conn.execute(f"PRAGMA table_info({table})").fetchall())


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        '''
        CREATE TABLE IF NOT EXISTS boards (
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL,
          active TEXT NOT NULL DEFAULT '否'
        );
        CREATE TABLE IF NOT EXISTS probes (
          id INTEGER PRIMARY KEY,
          board_id INTEGER NOT NULL,
          name TEXT NOT NULL,
          celsius REAL NOT NULL,
          alive TEXT NOT NULL DEFAULT '是',
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tier_state (
          board_id INTEGER PRIMARY KEY,
          tier TEXT NOT NULL,
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS budget (
          board_id INTEGER PRIMARY KEY,
          points_left INTEGER NOT NULL,
          points_cap INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS cool_state (
          board_id INTEGER PRIMARY KEY,
          remain_sec INTEGER NOT NULL,
          forced TEXT NOT NULL DEFAULT '否',
          fan TEXT NOT NULL DEFAULT '怠速'
        );
        CREATE TABLE IF NOT EXISTS rules (
          id INTEGER PRIMARY KEY CHECK (id = 1),
          up_celsius REAL NOT NULL,
          down_celsius REAL NOT NULL,
          cool_seconds INTEGER NOT NULL,
          write_cost INTEGER NOT NULL,
          frozen TEXT NOT NULL DEFAULT '否'
        );
        CREATE TABLE IF NOT EXISTS write_log (
          id INTEGER PRIMARY KEY,
          board_id INTEGER NOT NULL,
          payload TEXT NOT NULL,
          result TEXT NOT NULL,
          tier_seen TEXT NOT NULL,
          budget_after INTEGER,
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS load_log (
          id INTEGER PRIMARY KEY,
          board_id INTEGER NOT NULL,
          action TEXT NOT NULL,
          delta_c REAL NOT NULL,
          result TEXT NOT NULL,
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS inflight (
          id INTEGER PRIMARY KEY,
          board_id INTEGER NOT NULL,
          payload TEXT NOT NULL,
          state TEXT NOT NULL,
          tier_at_start TEXT NOT NULL,
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY,
          board_id INTEGER NOT NULL,
          kind TEXT NOT NULL,
          detail TEXT NOT NULL DEFAULT '',
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS verify_proj (
          id INTEGER PRIMARY KEY,
          board_id INTEGER NOT NULL,
          kind TEXT NOT NULL,
          projection TEXT NOT NULL,
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS store_kv (
          board_id INTEGER NOT NULL,
          key TEXT NOT NULL,
          value TEXT NOT NULL,
          PRIMARY KEY(board_id, key)
        );
        /* 听法：全局唯一，一次只听一种，粘性，跨进程持久化 */
        CREATE TABLE IF NOT EXISTS settings (
          key TEXT PRIMARY KEY,
          value TEXT NOT NULL
        );
        /* 缺行审计：本拍改档对应行被制造缺失的可核证据，禁止物理删除无关行冒充 */
        CREATE TABLE IF NOT EXISTS missing_audit (
          id INTEGER PRIMARY KEY,
          board_id INTEGER NOT NULL,
          doctrine TEXT NOT NULL,
          tier TEXT NOT NULL,
          detail TEXT NOT NULL,
          removed_event_id INTEGER,
          rows_before INTEGER NOT NULL,
          rows_after INTEGER NOT NULL,
          other_board_delta INTEGER NOT NULL DEFAULT 0,
          patched TEXT NOT NULL DEFAULT '否',
          patched_event_id INTEGER,
          at TEXT NOT NULL
        );
        /* 半截改档：掐在改档未完成的半成品，必须档名与烫迹同回 */
        CREATE TABLE IF NOT EXISTS half_change (
          id INTEGER PRIMARY KEY,
          board_id INTEGER NOT NULL,
          target_tier TEXT NOT NULL,
          prev_tier TEXT NOT NULL,
          state TEXT NOT NULL,
          at TEXT NOT NULL
        );
        /* 夹具袋：当前载入的命名对拍场景 */
        CREATE TABLE IF NOT EXISTS fixture_bag (
          id INTEGER PRIMARY KEY CHECK (id = 1),
          bag TEXT NOT NULL,
          loaded_at TEXT NOT NULL
        );
        '''
    )
    # 旧库迁移：write_log 增补许写口径列
    if not _has_column(conn, "write_log", "effective_tier"):
        conn.execute("ALTER TABLE write_log ADD COLUMN effective_tier TEXT NOT NULL DEFAULT ''")
    if not _has_column(conn, "write_log", "doctrine"):
        conn.execute("ALTER TABLE write_log ADD COLUMN doctrine TEXT NOT NULL DEFAULT ''")
    if not _has_column(conn, "write_log", "cost_points"):
        conn.execute("ALTER TABLE write_log ADD COLUMN cost_points INTEGER NOT NULL DEFAULT 0")
    if not _has_column(conn, "write_log", "change_done"):
        conn.execute("ALTER TABLE write_log ADD COLUMN change_done TEXT NOT NULL DEFAULT ''")

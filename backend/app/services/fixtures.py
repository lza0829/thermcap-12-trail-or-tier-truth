from __future__ import annotations
import sqlite3
from app.services import thermal as th
from app.services.common import (
    BAG_UGLY,
    BAG_FULL,
    BAG_HALF,
    FIXTURE_BAGS,
    PAYLOAD_UGLY,
    PAYLOAD_FULL,
    TRAIL_ROWS_TARGET,
    now,
)


def _reset_board_state(conn: sqlite3.Connection, board_id: int) -> None:
    """载入夹具前，把该板芯的动态痕迹清空（种子静态数据之外全部重来）。"""
    for table in (
        "events", "write_log", "inflight", "load_log",
        "missing_audit", "half_change", "verify_proj",
    ):
        conn.execute(f"DELETE FROM {table} WHERE board_id=?", (board_id,))
    conn.execute("DELETE FROM store_kv WHERE board_id=?", (board_id,))
    conn.execute("DELETE FROM fixture_bag WHERE id=1")


def _stamp_bag(conn: sqlite3.Connection, bag: str) -> None:
    conn.execute(
        "INSERT INTO fixture_bag(id, bag, loaded_at) VALUES (1,?,?) "
        "ON CONFLICT(id) DO UPDATE SET bag=excluded.bag, loaded_at=excluded.loaded_at",
        (bag, now()),
    )


def _pad_events(conn: sqlite3.Connection, board_id: int, target: int, tag: str) -> int:
    """用与改档无关的现场事件把烫迹行数补齐到 target，返回补的条数。"""
    have = th.count_events(conn, board_id)
    n = 0
    i = have
    while th.count_events(conn, board_id) < target:
        i += 1
        th.add_event(conn, board_id, "现场旁读", f"{tag}{i}")
        n += 1
    return n


def load_ugly(conn: sqlite3.Connection, board_id: int) -> dict:
    """
    烫迹丑（主袋，另袋）：主芯打到降频 → 制造本拍改档行缺失 →
    用现场旁读把烫迹补到 12 行（缺的那行仍缺），许写用丑字载荷。
    """
    doctrine = th.get_doctrine(conn)
    _reset_board_state(conn, board_id)
    th.set_tier(conn, board_id, "降频", "夹具:烫迹丑")
    made = th.manufacture_missing(conn, board_id)
    padded = _pad_events(conn, board_id, TRAIL_ROWS_TARGET, "丑")
    _stamp_bag(conn, BAG_UGLY)
    th.refresh_verify(conn, board_id)
    status = th.change_status(conn, board_id)
    return {
        "夹具袋": BAG_UGLY,
        "板芯": board_id,
        "听法": doctrine,
        "档名": status["档名"],
        "改档完成": status["改档完成"],
        "改档行存在": status["改档行存在"],
        "烫迹行数": th.count_events(conn, board_id),
        "补旁读条数": padded,
        "缺行审计": made,
        "许写载荷": PAYLOAD_UGLY,
        "载荷长度": len(PAYLOAD_UGLY),
    }


def load_full(conn: sqlite3.Connection, board_id: int) -> dict:
    """
    满迹12甲（对照袋，不得当缺行主袋）：档名与改档行齐全，
    烫迹同样 12 行，但载荷是单字“甲”，旁证串长度必须与烫迹丑不同。
    """
    doctrine = th.get_doctrine(conn)
    _reset_board_state(conn, board_id)
    th.set_tier(conn, board_id, "降频", "夹具:满迹12甲")
    change_event_id = th.find_change_event_id(conn, board_id, "降频")
    padded = _pad_events(conn, board_id, TRAIL_ROWS_TARGET, "甲")
    _stamp_bag(conn, BAG_FULL)
    th.refresh_verify(conn, board_id)
    status = th.change_status(conn, board_id)
    return {
        "夹具袋": BAG_FULL,
        "板芯": board_id,
        "听法": doctrine,
        "档名": status["档名"],
        "改档完成": "是",
        "改档行存在": "是",
        "改档行id": change_event_id,
        "烫迹行数": th.count_events(conn, board_id),
        "补旁读条数": padded,
        "许写载荷": PAYLOAD_FULL,
        "载荷长度": len(PAYLOAD_FULL),
        "无缺行审计": len(th.list_missing_audits(conn, board_id)) == 0,
    }


def load_half(conn: sqlite3.Connection, board_id: int) -> dict:
    """
    半12（半截袋）：掐在改档未完成——发起半截改档到降频后立刻失败，
    档名与烫迹同回原档（全速），烫迹里只有“半截改档失败”行、没有降频改档行。
    """
    doctrine = th.get_doctrine(conn)
    _reset_board_state(conn, board_id)
    # 起点必须是一个已完成的原档
    th.set_tier(conn, board_id, "全速", "夹具:半12起点")
    begin = th.begin_half_change(conn, board_id, "降频")
    failed = th.fail_half_change(conn, board_id, begin["半截id"])
    _pad_events(conn, board_id, TRAIL_ROWS_TARGET, "半")
    _stamp_bag(conn, BAG_HALF)
    th.refresh_verify(conn, board_id)
    status = th.change_status(conn, board_id)
    return {
        "夹具袋": BAG_HALF,
        "板芯": board_id,
        "听法": doctrine,
        "档名": status["档名"],
        "有效档": status["有效档"],
        "改档完成": status["改档完成"],
        "目标档改档行存在": failed["目标档改档行存在"],
        "烫迹行数": th.count_events(conn, board_id),
        "半截id": begin["半截id"],
    }


def load_bag(conn: sqlite3.Connection, board_id: int, bag: str) -> dict:
    if bag not in FIXTURE_BAGS:
        raise ValueError("未知夹具袋")
    if bag == BAG_UGLY:
        return load_ugly(conn, board_id)
    if bag == BAG_FULL:
        return load_full(conn, board_id)
    return load_half(conn, board_id)


def current_bag(conn: sqlite3.Connection) -> dict | None:
    row = conn.execute("SELECT * FROM fixture_bag WHERE id=1").fetchone()
    return dict(row) if row else None

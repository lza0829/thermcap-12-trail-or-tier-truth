from __future__ import annotations
import sqlite3
from app.services.common import (
    TIERS,
    DOCTRINES,
    DEFAULT_DOCTRINE,
    TIER_COST_MULTIPLIER,
    now,
)


# ---------- 基础读数 ----------

def active_board_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM boards WHERE active='是' LIMIT 1").fetchone()
    if not row:
        raise RuntimeError("无活动板芯")
    return int(row["id"])


def get_tier(conn: sqlite3.Connection, board_id: int) -> str:
    """档位页口径：当前档名，以 tier_state 为准（烫迹缺行不否决已显示的档名）。"""
    row = conn.execute("SELECT tier FROM tier_state WHERE board_id=?", (board_id,)).fetchone()
    return row["tier"] if row else "全速"


def get_budget(conn: sqlite3.Connection, board_id: int) -> tuple[int, int]:
    row = conn.execute("SELECT points_left, points_cap FROM budget WHERE board_id=?", (board_id,)).fetchone()
    return (int(row["points_left"]), int(row["points_cap"])) if row else (0, 0)


def get_rules(conn: sqlite3.Connection) -> sqlite3.Row:
    return conn.execute("SELECT * FROM rules WHERE id=1").fetchone()


def max_probe_c(conn: sqlite3.Connection, board_id: int) -> float:
    row = conn.execute(
        "SELECT MAX(celsius) AS c FROM probes WHERE board_id=? AND alive='是'",
        (board_id,),
    ).fetchone()
    return float(row["c"] or 0.0)


def add_event(conn: sqlite3.Connection, board_id: int, kind: str, detail: str = "") -> int:
    cur = conn.execute(
        "INSERT INTO events(board_id, kind, detail, at) VALUES (?,?,?,?)",
        (board_id, kind, detail, now()),
    )
    return int(cur.lastrowid)


def count_events(conn: sqlite3.Connection, board_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) AS c FROM events WHERE board_id=?", (board_id,)
        ).fetchone()["c"]
    )


def list_events(conn: sqlite3.Connection, board_id: int, limit: int = 50) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM events WHERE board_id=? ORDER BY id DESC LIMIT ?", (board_id, limit)
    ).fetchall()


# ---------- 听法（全局唯一、粘性、持久化） ----------

def get_doctrine(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT value FROM settings WHERE key='doctrine'").fetchone()
    val = row["value"] if row else DEFAULT_DOCTRINE
    return val if val in DOCTRINES else DEFAULT_DOCTRINE


def set_doctrine(conn: sqlite3.Connection, doctrine: str) -> str:
    if doctrine not in DOCTRINES:
        raise ValueError("未知听法")
    conn.execute(
        "INSERT INTO settings(key, value) VALUES ('doctrine', ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (doctrine,),
    )
    return doctrine


# ---------- 改档与改档完成判定 ----------

def set_tier(conn: sqlite3.Connection, board_id: int, tier: str, detail: str) -> None:
    """正常改档：档名与改档烫迹行同窗写入（半截失败路径才允许拆开同回）。"""
    if tier not in TIERS:
        raise ValueError("未知档位")
    conn.execute(
        "INSERT INTO tier_state(board_id, tier, at) VALUES (?,?,?) "
        "ON CONFLICT(board_id) DO UPDATE SET tier=excluded.tier, at=excluded.at",
        (board_id, tier, now()),
    )
    add_event(conn, board_id, "改档", f"{tier}|{detail}")


def find_change_event_id(conn: sqlite3.Connection, board_id: int, tier: str) -> int | None:
    """本拍改档对应行：最近一条 kind=改档 且 detail 以 '档名|' 起头的烫迹行。"""
    row = conn.execute(
        "SELECT id FROM events WHERE board_id=? AND kind='改档' AND detail LIKE ? "
        "ORDER BY id DESC LIMIT 1",
        (board_id, f"{tier}|%"),
    ).fetchone()
    return int(row["id"]) if row else None


def last_completed_tier(conn: sqlite3.Connection, board_id: int) -> str:
    """听烫迹口径：最近一次有改档行坐实的档；烫迹里从无改档行则回落到全速。"""
    row = conn.execute(
        "SELECT detail FROM events WHERE board_id=? AND kind='改档' ORDER BY id DESC LIMIT 1",
        (board_id,),
    ).fetchone()
    if not row:
        return "全速"
    return str(row["detail"]).split("|", 1)[0]


def change_status(conn: sqlite3.Connection, board_id: int) -> dict:
    """
    改档是否完成——只跟“当前档名 vs 对应改档烫迹行”，
    不跟预算余量、不跟探温度数、不跟冷却。
    """
    displayed = get_tier(conn, board_id)
    event_id = find_change_event_id(conn, board_id, displayed)
    has_row = event_id is not None
    open_audit = get_open_missing(conn, board_id, displayed)
    doctrine = get_doctrine(conn)
    if doctrine == "听档位":
        # 听档位：以当前档名为准，缺行不否决已显示的降频，只挂可核差异态
        effective = displayed
        done = True
        discrepancy = (not has_row) or open_audit is not None
    else:
        # 听烫迹：没有改档事件就不算改档完成，有效档回落到最近已完成档（可核差异态）
        effective = last_completed_tier(conn, board_id) if not has_row else displayed
        done = has_row
        discrepancy = not has_row
    return {
        "听法": doctrine,
        "档名": displayed,
        "有效档": effective,
        "改档完成": "是" if done else "否",
        "改档行存在": "是" if has_row else "否",
        "改档行id": event_id,
        "差异态": "是" if discrepancy else "否",
        "缺行审计id": open_audit["id"] if open_audit else None,
    }


def effective_tier(conn: sqlite3.Connection, board_id: int) -> str:
    return change_status(conn, board_id)["有效档"]


def write_cost_for(tier: str, base_cost: int) -> int:
    """限写口径：全速 1×、降频 2×。只读/停写在调用处直接拒写。"""
    return int(base_cost) * TIER_COST_MULTIPLIER.get(tier, 1)


# ---------- 缺行制造 / 补行（只针对本拍改档对应行，可核） ----------

def get_open_missing(conn: sqlite3.Connection, board_id: int, tier: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM missing_audit WHERE board_id=? AND tier=? AND patched='否' "
        "ORDER BY id DESC LIMIT 1",
        (board_id, tier),
    ).fetchone()


def manufacture_missing(conn: sqlite3.Connection, board_id: int) -> dict:
    """
    把主芯打到降频后，清掉本拍改档对应的那一条烫迹行。
    红线：只能删本拍改档行；制造前后行数拓印、副芯行数差（须为 0）一并落审计。
    """
    doctrine = get_doctrine(conn)
    tier = get_tier(conn, board_id)
    event_id = find_change_event_id(conn, board_id, tier)
    if event_id is None:
        raise ValueError("本拍改档对应烫迹行已缺失，不可重复制造缺行")
    other_board = conn.execute(
        "SELECT id FROM boards WHERE id!=? ORDER BY id LIMIT 1", (board_id,)
    ).fetchone()
    other_before = count_events(conn, int(other_board["id"])) if other_board else 0
    rows_before = count_events(conn, board_id)
    removed = conn.execute(
        "SELECT kind, detail FROM events WHERE id=? AND board_id=?", (event_id, board_id)
    ).fetchone()
    conn.execute("DELETE FROM events WHERE id=? AND board_id=?", (event_id, board_id))
    rows_after = count_events(conn, board_id)
    other_after = count_events(conn, int(other_board["id"])) if other_board else 0
    other_delta = other_after - other_before
    cur = conn.execute(
        "INSERT INTO missing_audit(board_id, doctrine, tier, detail, removed_event_id, "
        "rows_before, rows_after, other_board_delta, patched, at) "
        "VALUES (?,?,?,?,?,?,?,?,'否',?)",
        (
            board_id, doctrine, tier, removed["detail"] if removed else "",
            event_id, rows_before, rows_after, other_delta, now(),
        ),
    )
    audit_id = int(cur.lastrowid)
    return {
        "缺行审计id": audit_id,
        "板芯": board_id,
        "档名": tier,
        "删掉事件id": event_id,
        "制造前行数": rows_before,
        "制造后行数": rows_after,
        "副芯行数差": other_delta,
        "听法": doctrine,
    }


def backfill_missing(conn: sqlite3.Connection, board_id: int, audit_id: int) -> dict:
    """事后补行：补的是本拍改档对应行，带补行标记；补前的许写口径不被追溯改写。"""
    row = conn.execute(
        "SELECT * FROM missing_audit WHERE id=? AND board_id=?", (audit_id, board_id)
    ).fetchone()
    if not row:
        raise ValueError("缺行审计不存在")
    if row["patched"] == "是":
        raise ValueError("该缺行已补，不可重复补行")
    new_id = add_event(conn, board_id, "改档", f"{row['tier']}|补行:{row['detail']}")
    conn.execute(
        "UPDATE missing_audit SET patched='是', patched_event_id=? WHERE id=?",
        (new_id, audit_id),
    )
    return {"缺行审计id": audit_id, "补行事件id": new_id, "档名": row["tier"]}


def list_missing_audits(conn: sqlite3.Connection, board_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM missing_audit WHERE board_id=? ORDER BY id", (board_id,)
    ).fetchall()
    return [dict(r) for r in rows]


# ---------- 半截改档：失败必须档名与烫迹同回 ----------

def begin_half_change(conn: sqlite3.Connection, board_id: int, target_tier: str) -> dict:
    if target_tier not in TIERS:
        raise ValueError("未知档位")
    prev = get_tier(conn, board_id)
    hanging = conn.execute(
        "SELECT id FROM half_change WHERE board_id=? AND state='未完成' LIMIT 1", (board_id,)
    ).fetchone()
    if hanging:
        raise ValueError("已有半截改档未完成")
    cur = conn.execute(
        "INSERT INTO half_change(board_id, target_tier, prev_tier, state, at) "
        "VALUES (?,?,?,'未完成',?)",
        (board_id, target_tier, prev, now()),
    )
    return {"半截id": int(cur.lastrowid), "目标档": target_tier, "原档": prev}


def fail_half_change(conn: sqlite3.Connection, board_id: int, half_id: int) -> dict:
    """
    半截改档失败：档名 tier_state 回退到原档，烫迹只落“半截失败”行、
    绝不落目标档的改档行——档名与烫迹同回，两边都不承认这次改档。
    """
    row = conn.execute(
        "SELECT * FROM half_change WHERE id=? AND board_id=?", (half_id, board_id)
    ).fetchone()
    if not row:
        raise ValueError("半截改档不存在")
    if row["state"] != "未完成":
        raise ValueError("该半截改档已收口")
    conn.execute(
        "INSERT INTO tier_state(board_id, tier, at) VALUES (?,?,?) "
        "ON CONFLICT(board_id) DO UPDATE SET tier=excluded.tier, at=excluded.at",
        (board_id, row["prev_tier"], now()),
    )
    event_id = add_event(
        conn, board_id, "半截改档失败",
        f"目标{row['target_tier']}|回{row['prev_tier']}",
    )
    conn.execute("UPDATE half_change SET state='失败同回' WHERE id=?", (half_id,))
    return {
        "半截id": half_id,
        "档名": row["prev_tier"],
        "烫迹行id": event_id,
        "目标档改档行存在": "否"
        if find_change_event_id(conn, board_id, row["target_tier"]) is None
        else "是",
    }


# ---------- 烫核投影（跟听法的“改档是否完成”，不跟余量/温度） ----------

def refresh_verify(conn: sqlite3.Connection, board_id: int) -> None:
    status = change_status(conn, board_id)
    left, cap = get_budget(conn, board_id)
    c = max_probe_c(conn, board_id)
    cool = conn.execute(
        "SELECT remain_sec, forced, fan FROM cool_state WHERE board_id=?", (board_id,)
    ).fetchone()
    # 投影里的“改档完成”直接取听法判定，与预算余量、探温度数解耦
    proj = (
        f"听法={status['听法']};档名={status['档名']};有效档={status['有效档']};"
        f"改档完成={status['改档完成']};差异态={status['差异态']};"
        f"探温最高={c:.1f};预算={left}/{cap};"
        f"冷却秒={cool['remain_sec'] if cool else 0};急冷={cool['forced'] if cool else '否'}"
    )
    conn.execute("DELETE FROM verify_proj WHERE board_id=?", (board_id,))
    conn.execute(
        "INSERT INTO verify_proj(board_id, kind, projection, at) VALUES (?,?,?,?)",
        (board_id, "综合", proj, now()),
    )


def maybe_auto_tier(conn: sqlite3.Connection, board_id: int) -> None:
    rules = get_rules(conn)
    if rules and rules["frozen"] == "是":
        return
    c = max_probe_c(conn, board_id)
    cur = get_tier(conn, board_id)
    up = float(rules["up_celsius"])
    down = float(rules["down_celsius"])
    # simple ladder by temperature
    if c >= up + 15 and cur != "停写":
        set_tier(conn, board_id, "停写", f"高温{c:.1f}")
    elif c >= up + 5 and cur in ("全速", "降频"):
        set_tier(conn, board_id, "只读", f"高温{c:.1f}")
    elif c >= up and cur == "全速":
        set_tier(conn, board_id, "降频", f"过阈{c:.1f}")
    elif c <= down and cur != "全速":
        cool = conn.execute("SELECT remain_sec FROM cool_state WHERE board_id=?", (board_id,)).fetchone()
        if cool and int(cool["remain_sec"]) <= 0:
            set_tier(conn, board_id, "全速", f"冷却后{c:.1f}")


# ---------- 同窗对拍：档位/烫迹/许写/预算/烫核/探温 + 红灯清单 ----------

def admission_view(conn: sqlite3.Connection, board_id: int) -> dict:
    status = change_status(conn, board_id)
    left, cap = get_budget(conn, board_id)
    c = max_probe_c(conn, board_id)
    tier = status["档名"]
    effective = status["有效档"]
    doctrine = status["听法"]
    base_cost = int(get_rules(conn)["write_cost"])
    cost = write_cost_for(effective, base_cost) if effective not in ("只读", "停写") else None
    rows = count_events(conn, board_id)
    reds: list[str] = []

    # 红灯 1：烫迹无改档行时的两种错账（按听法对称）
    if status["改档行存在"] == "否":
        recent = conn.execute(
            "SELECT * FROM write_log WHERE board_id=? ORDER BY id DESC LIMIT 1", (board_id,)
        ).fetchone()
        if recent and str(recent["result"]).startswith("成功") and recent["effective_tier"] == "降频":
            if doctrine == "听烫迹":
                # 红线：听烫迹而烫迹无改档行，许写却按降频成功限写
                reds.append("红线:听烫迹而烫迹无改档行，许写却按降频成功限写（错账）")
            # 听档位侧：缺行不否决降频，按降频成功且挂差异态是合法口径，不红
        if doctrine == "听烫迹" and effective == "降频":
            reds.append("红灯:听烫迹侧改档未完成，有效档不得为降频")

    # 红灯 2：听档位档名已降频，许写却按全速成功且看不到任何降频约束
    if doctrine == "听档位" and tier == "降频":
        recent = conn.execute(
            "SELECT * FROM write_log WHERE board_id=? ORDER BY id DESC LIMIT 1", (board_id,)
        ).fetchone()
        if recent and str(recent["result"]).startswith("成功"):
            if recent["effective_tier"] != "降频" or int(recent["cost_points"] or 0) < write_cost_for("降频", base_cost):
                reds.append("红灯:听档位档名已降频，许写却按全速成功且无降频约束（错账）")

    # 红灯 3：投影的改档完成必须跟听法判定，不许拿档温投影冒充
    proj_row = conn.execute(
        "SELECT projection FROM verify_proj WHERE board_id=? ORDER BY id DESC LIMIT 1",
        (board_id,),
    ).fetchone()
    if proj_row and f"改档完成={status['改档完成']}" not in proj_row["projection"]:
        reds.append("红灯:烫核投影的改档完成与听法判定不一致")

    # 红灯 4：缺行审计与实际行数对不上
    for a in list_missing_audits(conn, board_id):
        if a["patched"] == "否" and a["other_board_delta"] != 0:
            reds.append(f"红灯:缺行审计{a['id']}副芯行数差非0（{a['other_board_delta']}），疑似删了无关行")
        if a["patched"] == "否" and find_change_event_id(conn, board_id, a["tier"]) is not None:
            reds.append(f"红灯:缺行审计{a['id']}标着未补，本拍改档行却已存在")

    # 旁证三件：档名原文、缺行证明/改档行原文、丑字载荷长度
    open_audit = get_open_missing(conn, board_id, tier)
    change_row = conn.execute(
        "SELECT id, detail FROM events WHERE board_id=? AND kind='改档' AND detail LIKE ? "
        "ORDER BY id DESC LIMIT 1",
        (board_id, f"{tier}|%"),
    ).fetchone()
    last_write = conn.execute(
        "SELECT payload FROM write_log WHERE board_id=? ORDER BY id DESC LIMIT 1", (board_id,)
    ).fetchone()
    evidence = {
        "档名原文": tier,
        "改档行原文": change_row["detail"] if change_row else None,
        "改档行id": change_row["id"] if change_row else None,
        "缺行证明": dict(open_audit) if open_audit else None,
        "丑字载荷长度": len(last_write["payload"]) if last_write else 0,
    }
    bag_row = conn.execute("SELECT bag, loaded_at FROM fixture_bag WHERE id=1").fetchone()
    return {
        "板芯": board_id,
        "听法": doctrine,
        "档位": tier,
        "有效档": effective,
        "改档完成": status["改档完成"],
        "差异态": status["差异态"],
        "改档行存在": status["改档行存在"],
        "烫迹行数": rows,
        "预算余量": left,
        "预算上限": cap,
        "探温最高": round(c, 1),
        "现档写扣点": cost,
        "基础写扣点": base_cost,
        "旁证": evidence,
        "夹具袋": bag_row["bag"] if bag_row else None,
        "红灯": reds,
        "对拍结论": "红" if reds else "绿",
    }

from __future__ import annotations
from datetime import datetime, timezone


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def row_dict(row) -> dict:
    return dict(row) if row is not None else {}


TIERS = ("全速", "降频", "只读", "停写")

# 听法（一次只听一种）
DOCTRINES = ("听档位", "听烫迹")
DEFAULT_DOCTRINE = "听档位"

# 限写口径：全速 1× 写扣点，降频 2× 写扣点（只读/停写拒写）
TIER_COST_MULTIPLIER = {
    "全速": 1,
    "降频": 2,
}

# 三个命名夹具袋（“袋”= 可载入的对拍场景，互不冒充）
BAG_UGLY = "烫迹丑"        # 主袋：12 行、本拍改档行缺失、丑字载荷
BAG_FULL = "满迹12甲"      # 对照袋：12 行齐全、甲字载荷、旁证串长度与丑不同
BAG_HALF = "半12"          # 半截袋：掐在改档未完成，档名与烫迹同回
FIXTURE_BAGS = (BAG_UGLY, BAG_FULL, BAG_HALF)

PAYLOAD_UGLY = "烫写丑字载荷八号"   # 8 字，许写烫迹丑用
PAYLOAD_FULL = "甲"               # 1 字，满迹对照用
TRAIL_ROWS_TARGET = 12            # 丑袋与满迹袋均为 12 行

#!/usr/bin/env python3 -I
"""
烫限匣验收脚本：双听法对称 + 缺行制造 + 三夹具袋 + 半截同回 + 进程重开五格。
直接打 HTTP API，服务进程须先起在 BASE。
"""
import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
import urllib.error
import urllib.parse

BASE = os.environ.get("BASE", "http://127.0.0.1:12800/api")
DB = os.environ["ACCEPT_DB"]
VENV = os.environ["VENV_PY"]

PASS, FAIL = 0, 0
LOG = []


def call(method, path, body=None):
    # 中文路径逐段百分号编码，查询串保留
    url = BASE + urllib.parse.quote(path, safe="/?=&")
    req = urllib.request.Request(url, method=method)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=10) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode()
        raise AssertionError(f"HTTP {e.code} {method} {path}: {detail}")


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        LOG.append(f"  PASS {name}")
    else:
        FAIL += 1
        LOG.append(f"  FAIL {name} {extra}")


def section(t):
    LOG.append(f"\n== {t} ==")


def wait_up(proc):
    url = BASE + urllib.parse.quote("/健康")
    for _ in range(60):
        if proc.poll() is not None:
            raise RuntimeError("server exited early")
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("server not up")


def start_server():
    env = dict(os.environ, THERMCAP_DB=DB)
    return subprocess.Popen(
        [VENV, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "12800"],
        cwd="/workspace/backend", env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def trail_rows():
    return call("GET", "/烫迹")["行数"]


def main():
    proc = start_server()
    try:
        wait_up(proc)
        base_cost = call("GET", "/温规")["温规"]["write_cost"]  # 5
        # 预算拉满，避免预算干扰听法判定
        call("POST", "/预算/重置", {})

        # ---------------- 听档位：缺行不否决降频，许写按降频 2× ----------------
        section("听档位 · 烫迹丑缺行主袋")
        call("POST", "/听法", {"doctrine": "听档位"})
        call("POST", "/预算/重置", {})
        ugly = call("POST", "/夹具/载入", {"bag": "烫迹丑"})
        check("丑袋档名=降频", ugly["档名"] == "降频", ugly)
        check("丑袋改档行不存在", ugly["改档行存在"] == "否", ugly)
        check("丑袋烫迹12行", ugly["烫迹行数"] == 12, ugly)
        check("丑袋丑字载荷长度8", ugly["载荷长度"] == 8, ugly)
        check("丑袋副芯行数差=0", ugly["缺行审计"]["副芯行数差"] == 0, ugly)
        check("丑袋制造前-后=1", ugly["缺行审计"]["制造前行数"] - ugly["缺行审计"]["制造后行数"] == 1, ugly)

        tier = call("GET", "/档位")
        check("档位页仍显示降频", tier["档位"] == "降频")
        check("听档位改档完成=是(缺行不否决)", tier["改档"]["改档完成"] == "是", tier["改档"])
        check("听档位挂差异态", tier["改档"]["差异态"] == "是", tier["改档"])
        check("听档位有效档=降频", tier["改档"]["有效档"] == "降频", tier["改档"])

        before = trail_rows()
        budget_before = call("GET", "/预算")["余量"]
        w = call("POST", "/许写", {"payload": "烫写丑字载荷八号"})
        check("听档位缺行许写成功", str(w["结果"]).startswith("成功"), w)
        check("听档位按降频2×扣点", w["扣点"] == base_cost * 2, w)
        check("预算按限写口径扣减", call("GET", "/预算")["余量"] == budget_before - base_cost * 2)
        check("许写后烫迹仍缺行(行数+1为许写行)", trail_rows() == before + 1)
        rec = call("GET", "/对拍")
        check("听档位对拍结论绿(允许缺行+降频)", rec["对拍结论"] == "绿", rec["红灯"])
        check("旁证档名原文=降频", rec["旁证"]["档名原文"] == "降频")
        check("旁证缺行证明存在", rec["旁证"]["缺行证明"] is not None)
        check("旁证丑字载荷长度8", rec["旁证"]["丑字载荷长度"] == 8)

        # 事后补行
        audit_id = rec["旁证"]["缺行证明"]["id"]
        patch = call("POST", "/缺行/补行", {"audit_id": audit_id})
        check("补行后改档行存在", call("GET", "/档位")["改档"]["改档行存在"] == "是")
        check("补行带补行标记", "补行" in call("GET", "/烫迹")["事件"][0]["detail"])

        # ---------------- 听烫迹：缺行即未完成，按降频成功=红灯 ----------------
        section("听烫迹 · 同场景对称验收")
        call("POST", "/预算/重置", {})
        ugly2 = call("POST", "/夹具/载入", {"bag": "烫迹丑"})
        call("POST", "/听法", {"doctrine": "听烫迹"})  # 载入后切听法，粘性
        chg = call("GET", "/档位")["改档"]
        check("听烫迹改档完成=否", chg["改档完成"] == "否", chg)
        check("听烫迹有效档回落全速", chg["有效档"] == "全速", chg)
        check("听烫迹差异态=是", chg["差异态"] == "是", chg)

        budget_before2 = call("GET", "/预算")["余量"]
        w2 = call("POST", "/许写", {"payload": "烫写丑字载荷八号"})
        check("听烫迹补行前许写按全速1×(非降频成功)", w2["有效档"] == "全速" and w2["扣点"] == base_cost, w2)
        check("听烫迹预算按全速扣", call("GET", "/预算")["余量"] == budget_before2 - base_cost)
        rec2 = call("GET", "/对拍")
        check("听烫迹无降频成功错账→绿", rec2["对拍结论"] == "绿", rec2["红灯"])

        # 连续第二笔缺行：重新载入丑袋（新审计行），听法粘性不翻听
        again = call("POST", "/夹具/载入", {"bag": "烫迹丑"})
        check("第二笔缺行听法不翻听", call("GET", "/听法")["听法"] == "听烫迹")
        check("第二笔缺行副芯差仍=0", again["缺行审计"]["副芯行数差"] == 0, again)
        w3 = call("POST", "/许写", {"payload": "烫写丑字载荷八号"})
        check("第二笔缺行仍不放行降频", w3["有效档"] != "降频", w3)

        # 红线：直接往库里插一条“缺行+降频成功”的脏回执，对拍必须红
        import sqlite3
        con = sqlite3.connect(DB)
        bid = con.execute("SELECT id FROM boards WHERE active='是'").fetchone()[0]
        left = con.execute("SELECT points_left FROM budget WHERE board_id=?", (bid,)).fetchone()[0]
        con.execute(
            "INSERT INTO write_log(board_id,payload,result,tier_seen,effective_tier,doctrine,cost_points,change_done,budget_after,at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (bid, "脏", "成功", "降频", "降频", "听烫迹", 10, "否", left, "2026-12-03T00:00:00Z"),
        )
        con.commit(); con.close()
        rec3 = call("GET", "/对拍")
        check("红线:听烫迹缺行却降频成功→对拍红", rec3["对拍结论"] == "红", rec3["红灯"])
        check("红灯文案点名错账", any("听烫迹" in r and "错账" in r for r in rec3["红灯"]), rec3["红灯"])

        # 补行后改档完成转是
        open_audit = call("GET", "/缺行/审计")["审计"]
        open_id = [a["id"] for a in open_audit if a["patched"] == "否"][-1]
        call("POST", "/缺行/补行", {"audit_id": open_id})
        check("补行后听烫迹改档完成=是", call("GET", "/档位")["改档"]["改档完成"] == "是")

        # ---------------- 满迹12甲对照袋 ----------------
        section("满迹12甲 · 齐全对照袋")
        full = call("POST", "/夹具/载入", {"bag": "满迹12甲"})
        check("满迹档名=降频", full["档名"] == "降频", full)
        check("满迹改档行存在", full["改档行存在"] == "是", full)
        check("满迹改档完成=是", full["改档完成"] == "是", full)
        check("满迹12行", full["烫迹行数"] == 12, full)
        check("满迹无缺行审计", full["无缺行审计"] is True, full)
        check("满迹载荷长度1", full["载荷长度"] == 1, full)
        check("满迹旁证串长度与丑不同(1 vs 8)", full["载荷长度"] != 8)
        wf = call("POST", "/许写", {"payload": "甲"})
        check("满迹降频写2×扣点", wf["扣点"] == base_cost * 2, wf)
        check("满迹对拍绿", call("GET", "/对拍")["对拍结论"] == "绿")

        # ---------------- 半12 半截失败档名与烫迹同回 ----------------
        section("半12 · 半截改档失败同回")
        half = call("POST", "/夹具/载入", {"bag": "半12"})
        check("半袋档名回全速", half["档名"] == "全速", half)
        check("半袋目标降频改档行不存在", half["目标档改档行存在"] == "否", half)
        check("半袋烫迹12行", half["烫迹行数"] == 12, half)
        chg_h = call("GET", "/档位")["改档"]
        check("半袋改档完成态与档名自洽(全速有起点行)", chg_h["有效档"] == "全速", chg_h)
        kinds = [e["kind"] for e in call("GET", "/烫迹")["事件"]]
        check("半袋烫迹含半截改档失败行", "半截改档失败" in kinds, kinds)
        check("半袋烫迹无降频改档行", not any(
            e["kind"] == "改档" and e["detail"].startswith("降频") for e in call("GET", "/烫迹")["事件"]
        ))

        # 手工再演一次半截失败同回
        call("POST", "/档位/手动", {"tier": "全速"})
        b = call("POST", "/半截/开始", {"target_tier": "降频"})
        f = call("POST", "/半截/失败", {"id": b["半截id"]})
        check("手工半截档名回原档", f["档名"] == "全速", f)
        check("手工半截目标档行不落库", f["目标档改档行存在"] == "否", f)

        # ---------------- 副芯隔离 ----------------
        section("副芯 · 缺行不串板")
        call("POST", "/板芯/切换", {"board_id": 2})
        sub_audit_before = call("GET", "/缺行/审计")["审计"]
        check("副芯初始无缺行审计", len(sub_audit_before) == 0, sub_audit_before)
        call("POST", "/档位/手动", {"tier": "降频"})
        sub_make = call("POST", "/缺行/制造", {})
        check("副芯缺行审计独立落板", sub_make["板芯"] == 2, sub_make)
        check("副芯制造缺行副芯差=0", sub_make["副芯行数差"] == 0, sub_make)
        call("POST", "/板芯/切换", {"board_id": 1})
        main_audit = call("GET", "/缺行/审计")["审计"]
        check("主芯审计未被副芯改写(仍只属主芯)", all(a["board_id"] == 1 for a in main_audit), main_audit)

        # ---------------- 烫核投影跟听法 ----------------
        section("烫核 · 投影跟听法不跟余量/温度")
        call("POST", "/夹具/载入", {"bag": "烫迹丑"})
        call("POST", "/听法", {"doctrine": "听档位"})
        v1 = call("GET", "/烫核")
        check("听档位投影改档完成=是", "改档完成=是" in v1["投影"][0]["projection"], v1["投影"])
        call("POST", "/听法", {"doctrine": "听烫迹"})
        v2 = call("GET", "/烫核")
        check("听烫迹投影改档完成=否", "改档完成=否" in v2["投影"][0]["projection"], v2["投影"])
        check("投影含探温与预算但完成态不随它们", "探温最高=" in v2["投影"][0]["projection"] and "预算=" in v2["投影"][0]["projection"])

        # ---------------- 进程重开五格持久化 ----------------
        section("进程重开 · 五格仍可读")
        call("POST", "/夹具/载入", {"bag": "烫迹丑"})
        call("POST", "/听法", {"doctrine": "听烫迹"})
        snapshot = {
            "档名": call("GET", "/档位")["档位"],
            "缺行证明": call("GET", "/对拍")["旁证"]["缺行证明"],
            "许写成败": call("POST", "/许写", {"payload": "烫写丑字载荷八号"})["结果"],
            "烫核投影": call("GET", "/烫核")["投影"][0]["projection"],
            "制造前行数": call("GET", "/缺行/审计")["审计"][-1]["rows_before"],
            "听法": call("GET", "/听法")["听法"],
        }
        os.kill(proc.pid, signal.SIGTERM)
        proc.wait(timeout=10)
        proc = start_server()
        wait_up(proc)
        after = {
            "档名": call("GET", "/档位")["档位"],
            "缺行证明": call("GET", "/对拍")["旁证"]["缺行证明"],
            "许写成败": call("GET", "/许写")["回执"][0]["result"],
            "烫核投影": call("GET", "/烫核")["投影"][0]["projection"],
            "制造前行数": call("GET", "/缺行/审计")["审计"][-1]["rows_before"],
            "听法": call("GET", "/听法")["听法"],
        }
        for k in ("档名", "许写成败", "烫核投影", "制造前行数", "听法"):
            check(f"重开后{k}一致", snapshot[k] == after[k], f"{snapshot[k]} != {after[k]}")
        check("重开后缺行证明同一审计id",
              snapshot["缺行证明"]["id"] == after["缺行证明"]["id"]
              and after["缺行证明"]["patched"] == "否", after["缺行证明"])

    finally:
        if proc.poll() is None:
            os.kill(proc.pid, signal.SIGTERM)
            proc.wait(timeout=10)

    print("\n".join(LOG))
    print(f"\n合计 PASS={PASS} FAIL={FAIL}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()

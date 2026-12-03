import React, { useEffect, useState } from "react";
import { api } from "../api";

const BAGS = ["烫迹丑", "满迹12甲", "半12"];

export default function Reconcile() {
  const [data, setData] = useState(null);
  const [fixture, setFixture] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState("");

  const load = async () => {
    try {
      const [v, f] = await Promise.all([api("/对拍"), api("/夹具")]);
      setData(v);
      setFixture(f);
      setErr("");
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  useEffect(() => { load(); }, []);

  const act = async (label, fn) => {
    setErr("");
    setBusy(label);
    try {
      await fn();
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    } finally {
      setBusy("");
    }
  };

  const green = data?.对拍结论 === "绿";
  const ev = data?.旁证;

  return (
    <div>
      <h1>对拍</h1>
      <p className="lead">
        档位、烫迹、许写、预算、烫核、探温同窗六读。烫核投影的“改档完成”只跟听法，不跟预算余量、不跟探温度数。
        缺烫迹列表控件或档位读数对拍先红。
      </p>
      {err && <div className="err">{err}</div>}

      <div className="card">
        <h2>对拍结论</h2>
        <div className={`metric ${green ? "ok" : "bad"}`}>{data ? (green ? "绿" : "红") : "-"}</div>
        {!!data?.红灯?.length && (
          <ul className="redlist">
            {data.红灯.map((r, i) => <li key={i} className="bad">{r}</li>)}
          </ul>
        )}
      </div>

      <div className="grid" style={{ marginTop: 12 }}>
        <div className="card"><h2>听法</h2><div className="metric">{data?.听法 ?? "-"}</div></div>
        <div className="card"><h2>档位 / 有效档</h2><div className="metric">{data ? `${data.档位} / ${data.有效档}` : "-"}</div></div>
        <div className="card">
          <h2>改档完成</h2>
          <div className={`metric ${data?.改档完成 === "是" ? "ok" : "bad"}`}>{data?.改档完成 ?? "-"}</div>
          <div className="muted">差异态 {data?.差异态 ?? "-"} · 改档行 {data?.改档行存在 ?? "-"}</div>
        </div>
        <div className="card"><h2>烫迹行数</h2><div className="metric">{data?.烫迹行数 ?? "-"}</div></div>
        <div className="card"><h2>预算余量</h2><div className="metric">{data ? `${data.预算余量}/${data.预算上限}` : "-"}</div></div>
        <div className="card"><h2>探温最高℃（旁读）</h2><div className="metric">{data?.探温最高 ?? "-"}</div><div className="muted">只作现场旁读，不进听法格</div></div>
        <div className="card"><h2>现档写扣点</h2><div className="metric">{data?.现档写扣点 ?? "-"}</div><div className="muted">全速 1× · 降频 2×（基础 {data?.基础写扣点}）</div></div>
        <div className="card"><h2>夹具袋</h2><div className="metric">{data?.夹具袋 ?? "未载入"}</div></div>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>旁证三件（须同时支一侧）</h2>
        <table>
          <tbody>
            <tr><th>档名原文</th><td>{ev?.档名原文 ?? "-"}</td></tr>
            <tr>
              <th>改档行原文 / 缺行证明</th>
              <td>
                {ev?.改档行原文
                  ? `#${ev.改档行id} ${ev.改档行原文}`
                  : ev?.缺行证明
                    ? `缺行审计#${ev.缺行证明.id} 删事件#${ev.缺行证明.removed_event_id} ${ev.缺行证明.rows_before}→${ev.缺行证明.rows_after}行 副芯差${ev.缺行证明.other_board_delta} 已补=${ev.缺行证明.patched}`
                    : "无"}
              </td>
            </tr>
            <tr><th>丑字载荷长度</th><td>{ev?.丑字载荷长度 ?? 0}（烫迹丑=8，满迹12甲=1，须不同）</td></tr>
          </tbody>
        </table>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>夹具袋（另袋，互不冒充）</h2>
        <div className="muted" style={{ marginBottom: 8 }}>当前：{fixture?.夹具?.bag ?? "未载入"}</div>
        <div className="row">
          {BAGS.map((b) => (
            <button key={b} disabled={!!busy} onClick={() => act(`载入${b}`, () => api("/夹具/载入", { method: "POST", body: JSON.stringify({ bag: b }) }))}>
              {busy === `载入${b}` ? "载入中…" : `载入 ${b}`}
            </button>
          ))}
        </div>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>缺行控件（只删本拍改档对应行，可核）</h2>
        <div className="row">
          <button disabled={!!busy} onClick={() => act("制造缺行", () => api("/缺行/制造", { method: "POST" }))}>
            {busy === "制造缺行" ? "处理中…" : "制造本拍缺行"}
          </button>
          <button
            disabled={!!busy || !ev?.缺行证明}
            onClick={() => act("补行", () => api("/缺行/补行", { method: "POST", body: JSON.stringify({ audit_id: ev.缺行证明.id }) }))}
          >
            {busy === "补行" ? "补行中…" : "事后补行"}
          </button>
          <button onClick={load}>刷新对拍</button>
        </div>
      </div>
    </div>
  );
}

import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Trail() {
  const [data, setData] = useState(null);
  const [view, setView] = useState(null);
  const [audits, setAudits] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState("");

  const load = async () => {
    try {
      const [t, v, a] = await Promise.all([api("/烫迹"), api("/对拍"), api("/缺行/审计")]);
      setData(t);
      setView(v);
      setAudits(a);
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

  const curTier = view?.档位;
  const changeRowMissing = view?.改档行存在 === "否";

  return (
    <div>
      <h1>烫迹</h1>
      <p className="lead">
        升档、降档、许写、加压、急冷事件流水。制造缺行只删本拍改档对应行；制造前后行数拓印、副芯行数差（须为 0）在审计里可核。
      </p>
      {err && <div className="err">{err}</div>}

      <div className="grid">
        <div className="card">
          <h2>烫迹行数</h2>
          <div className="metric">{data?.行数 ?? "-"}</div>
          <div className="muted">板芯 {data?.板芯 ?? "-"} · 夹具袋 {view?.夹具袋 ?? "未载入"}</div>
        </div>
        <div className="card">
          <h2>当前档名 / 改档行</h2>
          <div className="metric">{curTier ?? "-"}</div>
          <div className={changeRowMissing ? "bad" : "ok"} style={{ fontSize: 13, marginTop: 6 }}>
            {changeRowMissing ? `缺“${curTier}”改档行（差异态）` : `“${curTier}”改档行存在`}
          </div>
        </div>
        <div className="card">
          <h2>改档完成（听 {view?.听法 ?? "-"}）</h2>
          <div className={`metric ${view?.改档完成 === "是" ? "ok" : "bad"}`}>{view?.改档完成 ?? "-"}</div>
        </div>
      </div>

      <div className="row">
        <button disabled={!!busy} onClick={() => act("制造缺行", () => api("/缺行/制造", { method: "POST" }))}>
          {busy === "制造缺行" ? "处理中…" : "制造本拍缺行"}
        </button>
        <button
          disabled={!!busy || view?.旁证?.缺行证明 == null}
          onClick={() => act("补行", () => api("/缺行/补行", { method: "POST", body: JSON.stringify({ audit_id: view.旁证.缺行证明.id }) }))}
        >
          事后补行
        </button>
        <button onClick={load}>刷新</button>
      </div>

      <div className="card">
        <table>
          <thead><tr><th>id</th><th>种类</th><th>详情</th><th>时间</th></tr></thead>
          <tbody>
            {(data?.事件 || []).map((r) => (
              <tr key={r.id} className={r.kind === "改档" ? "row-change" : r.kind.includes("失败") ? "row-bad" : ""}>
                <td>{r.id}</td><td>{r.kind}</td><td>{r.detail}</td><td>{r.at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>缺行审计（拓印）</h2>
        <table>
          <thead>
            <tr><th>id</th><th>档名</th><th>删事件id</th><th>制造前行数</th><th>制造后行数</th><th>副芯行数差</th><th>已补</th><th>补行id</th></tr>
          </thead>
          <tbody>
            {(audits?.审计 || []).map((r) => (
              <tr key={r.id} className={r.other_board_delta !== 0 ? "row-bad" : ""}>
                <td>{r.id}</td><td>{r.tier}</td><td>{r.removed_event_id}</td>
                <td>{r.rows_before}</td><td>{r.rows_after}</td>
                <td className={r.other_board_delta === 0 ? "ok" : "bad"}>{r.other_board_delta}</td>
                <td>{r.patched}</td><td>{r.patched_event_id ?? "-"}</td>
              </tr>
            ))}
            {!(audits?.审计?.length) && <tr><td colSpan="8" className="muted">暂无缺行审计</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}

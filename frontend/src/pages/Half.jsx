import React, { useEffect, useState } from "react";
import { api } from "../api";

const TIERS = ["全速", "降频", "只读", "停写"];

export default function Half() {
  const [data, setData] = useState(null);
  const [halves, setHalves] = useState(null);
  const [payload, setPayload] = useState("半烫乙");
  const [target, setTarget] = useState("降频");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState("");

  const load = async () => {
    try {
      const [d, h] = await Promise.all([api("/半烫"), api("/半截")]);
      setData(d);
      setHalves(h);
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

  return (
    <div>
      <h1>半烫</h1>
      <p className="lead">
        半截改档掐在改档未完成：失败后档名与烫迹必须同回原档，目标档改档行不得落库。
        在途写收口按听法后的有效档与限写扣点。
      </p>
      {err && <div className="err">{err}</div>}

      <div className="card">
        <h2>半截改档（半12 水位）</h2>
        <div className="row">
          <select value={target} onChange={(e) => setTarget(e.target.value)}>
            {TIERS.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
          <button
            className="primary"
            disabled={!!busy}
            onClick={() => act("开始半截", () => api("/半截/开始", { method: "POST", body: JSON.stringify({ target_tier: target }) }))}
          >
            {busy === "开始半截" ? "处理中…" : "开始半截改档"}
          </button>
        </div>
        <table style={{ marginTop: 8 }}>
          <thead><tr><th>id</th><th>目标档</th><th>原档</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            {(halves?.半截 || []).map((r) => (
              <tr key={r.id} className={r.state.includes("失败") ? "row-bad" : ""}>
                <td>{r.id}</td><td>{r.target_tier}</td><td>{r.prev_tier}</td><td>{r.state}</td>
                <td>
                  {r.state === "未完成" && (
                    <button
                      disabled={!!busy}
                      onClick={() => act("失败同回", () => api("/半截/失败", { method: "POST", body: JSON.stringify({ id: r.id }) }))}
                    >
                      {busy === "失败同回" ? "同回中…" : "失败同回"}
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {!(halves?.半截?.length) && <tr><td colSpan="5" className="muted">暂无半截改档</td></tr>}
          </tbody>
        </table>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <h2>在途写（半烫收口）</h2>
        <div className="row">
          <input value={payload} maxLength={64} onChange={(e) => setPayload(e.target.value)} />
          <button className="primary" onClick={() => act("开始半烫", () => api("/半烫/开始", { method: "POST", body: JSON.stringify({ payload }) }))}>开始半烫</button>
          <button onClick={load}>刷新</button>
        </div>
        <table>
          <thead><tr><th>载荷</th><th>状态</th><th>起档</th><th>操作</th></tr></thead>
          <tbody>
            {(data?.在途 || []).map((r) => (
              <tr key={r.id}>
                <td>{r.payload}</td>
                <td>{r.state}</td>
                <td>{r.tier_at_start}</td>
                <td>
                  {r.state === "在途" && (
                    <>
                      <button onClick={() => act("收口", () => api("/半烫/收口", { method: "POST", body: JSON.stringify({ id: r.id, success: true }) }))}>成功收口</button>{" "}
                      <button onClick={() => act("回退", () => api("/半烫/收口", { method: "POST", body: JSON.stringify({ id: r.id, success: false }) }))}>回退</button>
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

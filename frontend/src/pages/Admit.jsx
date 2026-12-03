import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Admit() {
  const [data, setData] = useState(null);
  const [payload, setPayload] = useState("烫写丑字载荷八号");
  const [last, setLast] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/许写").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const submit = async () => {
    setErr("");
    try {
      const r = await api("/许写", { method: "POST", body: JSON.stringify({ payload }) });
      setLast(r);
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  const success = last && String(last.结果).startsWith("成功");
  return (
    <div>
      <h1>许写</h1>
      <p className="lead">
        按听法后的有效档与预算申请业务写。全速 1×、降频 2×写扣点，只读/停写拒写；
        听档位缺行期间已按降频（挂差异态），听烫迹补行前按降频成功即红灯错账。
      </p>
      {err && <div className="err">{err}</div>}
      <div className="row">
        <input value={payload} maxLength={64} onChange={(e) => setPayload(e.target.value)} />
        <button className="primary" onClick={submit}>申请许写</button>
        <button onClick={load}>刷新</button>
      </div>
      {last && (
        <div className="card">
          <h2>最近回执（对拍 {last.对拍结论}）</h2>
          <div className={success ? "ok" : "bad"}>{last.结果}</div>
          <div className="muted" style={{ marginTop: 6 }}>
            档名 {last.档位} · 有效档 {last.有效档} · 听法 {last.听法} · 改档完成 {last.改档完成} ·
            差异态 {last.差异态} · 扣点 {last.扣点} · 预算余 {last.预算余}
          </div>
          {!!last.红灯?.length && (
            <ul className="redlist">{last.红灯.map((r, i) => <li key={i} className="bad">{r}</li>)}</ul>
          )}
        </div>
      )}
      <div className="card" style={{ marginTop: 12 }}>
        <h2>落点</h2>
        <table>
          <thead><tr><th>键</th><th>值</th></tr></thead>
          <tbody>
            {(data?.落点 || []).map((r) => <tr key={r.key}><td>{r.key}</td><td>{r.value}</td></tr>)}
          </tbody>
        </table>
      </div>
      <div className="card" style={{ marginTop: 12 }}>
        <h2>回执列表</h2>
        <table>
          <thead>
            <tr><th>结果</th><th>载荷(长)</th><th>档名</th><th>有效档</th><th>听法</th><th>改档完成</th><th>扣点</th><th>预算后</th><th>时间</th></tr>
          </thead>
          <tbody>
            {(data?.回执 || []).map((r) => (
              <tr key={r.id} className={String(r.result).startsWith("成功") ? "" : "row-bad"}>
                <td>{r.result}</td>
                <td>{r.payload}（{r.payload.length}）</td>
                <td>{r.tier_seen}</td>
                <td>{r.effective_tier || "-"}</td>
                <td>{r.doctrine || "-"}</td>
                <td>{r.change_done || "-"}</td>
                <td>{r.cost_points}</td>
                <td>{r.budget_after}</td>
                <td>{r.at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

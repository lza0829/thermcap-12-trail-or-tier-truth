import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Verify() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/烫核").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const v = data?.对拍;
  return (
    <div>
      <h1>烫核</h1>
      <p className="lead">
        探温、档位、预算、冷却投影一屏。投影里的“改档完成”跟所听听法，不跟预算余量、不跟探温度数；
        禁止用“档温投影听谁”冒充“改档完成听档位还是听烫迹”。
      </p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        <div className="card">
          <h2>听法 / 改档完成</h2>
          <div className={`metric ${v?.改档完成 === "是" ? "ok" : "bad"}`}>{v?.改档完成 ?? "-"}</div>
          <div className="muted">{v?.听法 ?? "-"} · 档名 {v?.档位 ?? "-"} · 有效档 {v?.有效档 ?? "-"} · 差异 {v?.差异态 ?? "-"}</div>
        </div>
        <div className="card"><h2>最高℃（旁读）</h2><div className="metric">{data?.最高?.toFixed?.(1) ?? "-"}</div><div className="muted">不进听法格</div></div>
        <div className="card"><h2>预算</h2><div className="metric">{data?.预算 ? `${data.预算[0]}/${data.预算[1]}` : "-"}</div></div>
        <div className="card"><h2>对拍结论</h2><div className={`metric ${v?.对拍结论 === "绿" ? "ok" : "bad"}`}>{v?.对拍结论 ?? "-"}</div></div>
      </div>
      {!!v?.红灯?.length && (
        <div className="card" style={{ marginTop: 12 }}>
          <h2>红灯</h2>
          <ul className="redlist">{v.红灯.map((r, i) => <li key={i} className="bad">{r}</li>)}</ul>
        </div>
      )}
      <div className="card" style={{ marginTop: 12 }}>
        <h2>投影</h2>
        <table>
          <thead><tr><th>种类</th><th>投影</th><th>时间</th></tr></thead>
          <tbody>
            {(data?.投影 || []).map((r) => (
              <tr key={r.id}><td>{r.kind}</td><td>{r.projection}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row"><button onClick={load}>刷新烫核</button></div>
    </div>
  );
}

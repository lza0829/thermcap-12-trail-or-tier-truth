import React, { useEffect, useState } from "react";
import { api } from "../api";

const TIERS = ["全速", "降频", "只读", "停写"];

export default function Tier() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/档位").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const setManual = async (t) => {
    setErr("");
    try {
      await api("/档位/手动", { method: "POST", body: JSON.stringify({ tier: t }) });
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  const chg = data?.改档;
  const discrepancy = chg?.差异态 === "是";
  return (
    <div>
      <h1>档位</h1>
      <p className="lead">
        全速、降频、只读、停写。档名以本页为准；听档位时烫迹缺行不否决已显示的降频，只挂差异态，听烫迹时缺行即改档未完成。
      </p>
      {err && <div className="err">{err}</div>}
      <div className="grid">
        <div className="card">
          <h2>当前档名（档位页口径）</h2>
          <div className="metric">{data?.档位 || "-"}</div>
        </div>
        <div className="card">
          <h2>有效档（听法收口）</h2>
          <div className="metric">{chg?.有效档 ?? "-"}</div>
          <div className="muted">听 {chg?.听法 ?? "-"}</div>
        </div>
        <div className="card">
          <h2>改档完成</h2>
          <div className={`metric ${chg?.改档完成 === "是" ? "ok" : "bad"}`}>{chg?.改档完成 ?? "-"}</div>
          <div className="muted">改档行 {chg?.改档行存在 ?? "-"}{chg?.改档行id ? ` #${chg.改档行id}` : ""}</div>
        </div>
        <div className="card">
          <h2>差异态</h2>
          <div className={`metric ${discrepancy ? "bad" : "ok"}`}>{chg?.差异态 ?? "-"}</div>
          {discrepancy && <div className="muted">档名已显示但烫迹缺对应改档行，可去烫迹页核审计/补行</div>}
        </div>
      </div>
      <div className="row">
        {TIERS.map((t) => (
          <button key={t} className={t === data?.档位 ? "primary" : ""} onClick={() => setManual(t)}>{t}</button>
        ))}
        <button onClick={load}>刷新</button>
      </div>
    </div>
  );
}

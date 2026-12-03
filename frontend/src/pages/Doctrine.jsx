import React, { useEffect, useState } from "react";
import { api } from "../api";

export default function Doctrine() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/听法").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const choose = async (doctrine) => {
    setErr("");
    try {
      await api("/听法", { method: "POST", body: JSON.stringify({ doctrine }) });
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  const cur = data?.听法;
  return (
    <div>
      <h1>听法</h1>
      <p className="lead">
        改档完成听谁，一次只听一种，粘性落库。听档位：以当前档名为准，烫迹缺行不否决降频，许写按降频收口，缺行可事后补；
        听烫迹：没有改档事件就不算改档完成，补行前按降频成功算错账红灯。
      </p>
      {err && <div className="err">{err}</div>}
      <div className="card">
        <h2>当前听法</h2>
        <div className="metric">{cur || "-"}</div>
      </div>
      <div className="row">
        {(data?.可选 || ["听档位", "听烫迹"]).map((d) => (
          <button key={d} className={d === cur ? "primary" : ""} onClick={() => choose(d)}>{d}</button>
        ))}
        <button onClick={load}>刷新</button>
      </div>
      <div className="card" style={{ marginTop: 12 }}>
        <h2>两听法对称口径</h2>
        <table>
          <thead><tr><th>场景</th><th>听档位</th><th>听烫迹</th></tr></thead>
          <tbody>
            <tr>
              <td>档位显示降频但烫迹缺改档行</td>
              <td>改档完成=是，挂差异态，许写按降频 2×扣点</td>
              <td>改档完成=否，有效档回落到最近已完成档，降频成功即红灯</td>
            </tr>
            <tr>
              <td>事后补行</td>
              <td>允许；补前许写已须按降频</td>
              <td>补行前按降频成功算错；补齐后改档完成转是</td>
            </tr>
            <tr>
              <td>连续两笔缺行</td>
              <td colSpan="2">听法不翻听，第二笔沿用同一听法（粘性）</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}

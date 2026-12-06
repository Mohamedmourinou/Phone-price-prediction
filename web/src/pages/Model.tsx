import { useEffect, useState } from "react";
import { api, type ModelInfo } from "../api";

export default function Model() {
  const [info, setInfo] = useState<ModelInfo | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.model().then(setInfo).catch((e) => setError(e.message));
  }, []);

  if (error) return <p className="error">{error}</p>;
  if (!info?.report) return <p className="muted">Chargement…</p>;
  const { test, importance, interval_log } = info.report;
  const top = importance.slice(0, 12);
  const maxShare = top[0][1];

  return (
    <div className="model-page">
      <section className="card">
        <h1>Le modèle de prix</h1>
        <p className="muted">
          LightGBM entraîné sur les téléphones sortis avant 2024, testé sur ceux sortis en 2024-2025 qu'il n'a jamais
          vus : la situation réelle, estimer le prix d'un téléphone qui vient de sortir.
        </p>
        <table className="metrics">
          <thead>
            <tr>
              <th>Modèle</th>
              <th>Erreur médiane</th>
              <th>Erreur moyenne</th>
              <th>À ±20 % près</th>
            </tr>
          </thead>
          <tbody>
            {test.map((r) => (
              <tr key={r.model} className={r.model.includes("retenu") ? "chosen" : ""}>
                <td>{r.model}</td>
                <td>{r.median_abs_pct_error.toFixed(1).replace(".", ",")} %</td>
                <td>{Math.round(r.mean_abs_error_eur)} €</td>
                <td>{Math.round(r.within_20_pct)} %</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted">
          Intervalle affiché sur chaque fiche : de {Math.round((Math.exp(interval_log[0]) - 1) * 100)} % à +
          {Math.round((Math.exp(interval_log[1]) - 1) * 100)} % autour de la prédiction (80 % des téléphones de test y
          tombent).
        </p>
      </section>

      <section className="card">
        <h2>Ce qui fait le prix</h2>
        <ul className="importance">
          {top.map(([label, share]) => (
            <li key={label}>
              <span>{label}</span>
              <span className="bar">
                <span style={{ width: `${(share / maxShare) * 100}%` }} />
              </span>
              <span className="pct">{(share * 100).toFixed(0)} %</span>
            </li>
          ))}
        </ul>
        <p className="muted">
          Catalogue de recommandation : {info.catalogue.toLocaleString("fr-FR")} téléphones sortis depuis 2023. Besoin
          compris par : {info.parser === "llm" ? "LLM (Cohere)" : "règles"}.
        </p>
      </section>
    </div>
  );
}

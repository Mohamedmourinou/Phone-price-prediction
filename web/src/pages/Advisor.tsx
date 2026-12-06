import { useState } from "react";
import { api, euros, type Need, type Recommendation, storage, type Use, USE_LABELS, USES } from "../api";
import { PhoneSubtitle, PriceTag, ScoreBar } from "../components";

const EXAMPLES = [
  "Une très bonne batterie et un bon appareil photo, moins de 400 €",
  "Pour jouer à Genshin, budget autour de 600 €, pas de Xiaomi",
  "Un petit téléphone léger qui rentre dans la poche, max 300 €",
  "Je bosse sur des chantiers, il me faut un truc solide et étanche",
];
const LEVELS = ["", "apprécié", "important", "essentiel"];

function criteria(need: Need): string[] {
  const out: string[] = [];
  if (need.budget_min && need.budget_max) out.push(`${euros(need.budget_min)} à ${euros(need.budget_max)}`);
  else if (need.budget_max) out.push(`jusqu'à ${euros(need.budget_max)}`);
  else if (need.budget_min) out.push(`à partir de ${euros(need.budget_min)}`);
  if (need.os) out.push(need.os === "ios" ? "iPhone" : "Android");
  if (need.brands.length) out.push(need.brands.join(" ou "));
  if (need.excluded_brands.length) out.push(`sauf ${need.excluded_brands.join(", ")}`);
  for (const [use, level] of Object.entries(need.priorities) as [Use, number][]) {
    out.push(`${USE_LABELS[use]} : ${LEVELS[level]}`);
  }
  if (need.five_g) out.push("5G");
  if (need.nfc) out.push("NFC");
  if (need.wireless_charging) out.push("charge sans fil");
  if (need.water_resistant) out.push("étanche");
  if (need.min_storage_gb) out.push(`${storage(need.min_storage_gb)} minimum`);
  return out;
}

export default function Advisor() {
  const [text, setText] = useState("");
  const [result, setResult] = useState<Recommendation | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const ask = async (q: string) => {
    setText(q);
    setLoading(true);
    setError("");
    try {
      setResult(await api.recommend(q));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const wanted = result ? (Object.keys(result.need.priorities) as Use[]) : [];
  const shown = wanted.length ? wanted : [...USES];

  return (
    <div className="advisor">
      <section className="ask card">
        <h1>Quel téléphone vous faut-il ?</h1>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim().length >= 3) ask(text);
          }}
        >
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={2}
            placeholder="Décrivez votre besoin : usages, budget, marques…"
          />
          <button className="primary" disabled={loading || text.trim().length < 3}>
            {loading ? "Recherche…" : "Trouver"}
          </button>
        </form>
        <div className="examples">
          {EXAMPLES.map((e) => (
            <button key={e} className="chip" onClick={() => ask(e)} disabled={loading}>
              {e}
            </button>
          ))}
        </div>
      </section>

      {error && <p className="error">{error}</p>}

      {result && (
        <>
          <section className="understood">
            <span className="muted">
              Compris {result.parser === "llm" ? "par le LLM" : "par les règles"} :
            </span>
            {criteria(result.need).map((c) => (
              <span key={c} className="criterion">
                {c}
              </span>
            ))}
            {criteria(result.need).length === 0 && <span className="muted">aucun critère précis</span>}
          </section>

          {result.relaxed && (
            <p className="notice">
              Aucun téléphone ne correspond dans ce budget. Le moins cher qui répond au reste coûte{" "}
              {euros(result.relaxed.cheapest_eur)} : voici les plus proches.
            </p>
          )}
          {result.phones.length === 0 && <p className="notice">Aucun téléphone ne remplit tous ces critères.</p>}

          <section className="results">
            {result.phones.map((p, i) => (
              <a key={p.id} className="card phone" href={`#/t/${p.id}`}>
                <div className="phone-head">
                  <span className="rank">{i + 1}</span>
                  <div>
                    <h2>{p.name}</h2>
                    <PhoneSubtitle phone={p} />
                  </div>
                  <PriceTag phone={p} />
                </div>
                <div className="scores">
                  {shown.map((u) => (
                    <ScoreBar key={u} use={u} value={p.scores[u]} highlight={wanted.includes(u)} />
                  ))}
                </div>
                <ul className="reasons">
                  {p.reasons.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </a>
            ))}
          </section>
        </>
      )}
    </div>
  );
}

import { euros, type Phone, storage, type Use, USE_LABELS } from "./api";

export function PriceTag({ phone }: { phone: Phone }) {
  const gap = Math.round((phone.price_ratio - 1) * 100);
  return (
    <div className="price">
      <strong>
        {phone.price_is_estimate ? "≈ " : ""}
        {euros(phone.price_europe_eur)}
      </strong>
      {gap <= -10 ? (
        <span className="deal good">{-gap} % sous le prix attendu</span>
      ) : gap >= 15 ? (
        <span className="deal high">{gap} % au-dessus du prix attendu</span>
      ) : (
        <span className="deal">prix cohérent</span>
      )}
    </div>
  );
}

export function ScoreBar({ use, value, highlight }: { use: Use; value: number; highlight?: boolean }) {
  return (
    <div className={`score ${highlight ? "highlight" : ""}`}>
      <span>{USE_LABELS[use]}</span>
      <span className="bar">
        <span style={{ width: `${Math.max(3, value * 100)}%` }} />
      </span>
      <span className="score-value">{(value * 10).toFixed(1).replace(".", ",")}</span>
    </div>
  );
}

export function PhoneSubtitle({ phone }: { phone: Phone }) {
  return (
    <span className="muted">
      {storage(phone.storage_gb)} · {Math.round(phone.ram_gb)} Go de RAM · sorti en {phone.released.slice(0, 4)} ·{" "}
      <span className="market" title="Marché de lancement : le téléphone n'est pas forcément vendu en France">
        lancé {phone.market === "Europe" ? "en Europe" : `: ${phone.market}`}
      </span>
    </span>
  );
}

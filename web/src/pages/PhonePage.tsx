import { useEffect, useState } from "react";
import { api, euros, type FairPrice, type PhoneDetail, storage, USES } from "../api";
import { PhoneSubtitle, PriceTag, ScoreBar } from "../components";

const SPEC_LABELS: Record<string, (v: string | number | boolean) => string> = {
  screen_in: (v) => `Écran ${Number(v).toFixed(1).replace(".", ",")} pouces`,
  refresh_hz: (v) => `${v} Hz`,
  oled: (v) => (v ? "OLED" : "LCD"),
  battery_mah: (v) => `Batterie ${v} mAh`,
  mass_g: (v) => `${v} g`,
  main_camera_mp: (v) => `Capteur photo ${Math.round(Number(v))} Mpx`,
  rear_cameras: (v) => `${v} caméra(s) arrière`,
  optical_zoom: (v) => `Zoom optique x${String(v).replace(".", ",")}`,
  front_camera_mp: (v) => `Caméra frontale ${Math.round(Number(v))} Mpx`,
  soc_name: (v) => `Puce ${v}`,
  soc_nm: (v) => `Gravure ${v} nm`,
  cpu_mhz: (v) => `${v} MHz`,
  five_g: (v) => (v ? "5G" : "4G"),
  nfc: (v) => (v ? "NFC" : "Pas de NFC"),
  wireless_charging: (v) => (v ? "Charge sans fil" : "Pas de charge sans fil"),
  ip_liquids: (v) => `Étanchéité IPX${v}`,
};

const STORAGES = [64, 128, 256, 512, 1000];

// Model inputs as a person reads them.
function factorValue(feature: string, value: string | number | boolean | null): string | null {
  if (value === null || value === "") return null;
  if (typeof value === "boolean") return value ? "oui" : "non";
  if (typeof value !== "number") return String(value);
  const units: Record<string, (x: number) => string> = {
    months_since_2019: (x) => `${2019 + Math.floor((x - 1) / 12)}`,
    chip_age_years: (x) => (x <= 0 ? "puce de l'année" : `puce de ${x} an${x > 1 ? "s" : ""}`),
    screen_pixels: (x) => `${(x / 1e6).toFixed(1).replace(".", ",")} Mpx`,
    cpu_mhz: (x) => `${x} MHz`,
    battery_mah: (x) => `${x} mAh`,
    mass_g: (x) => `${x} g`,
    ram_gb: (x) => `${x} Go`,
    storage_gb: (x) => storage(x),
    screen_in: (x) => `${x.toFixed(1).replace(".", ",")} pouces`,
    refresh_hz: (x) => `${x} Hz`,
    main_camera_mp: (x) => `${Math.round(x)} Mpx`,
    front_camera_mp: (x) => `${Math.round(x)} Mpx`,
    optical_zoom: (x) => `x${x}`,
    soc_nm: (x) => `${x} nm`,
    ip_liquids: (x) => `IPX${x}`,
  };
  if (["oled", "five_g", "nfc", "wireless_charging", "water_resistant"].includes(feature)) return value ? "oui" : "non";
  return units[feature] ? units[feature](value) : String(value);
}

export default function PhonePage({ id }: { id: string }) {
  const [phone, setPhone] = useState<PhoneDetail | null>(null);
  const [error, setError] = useState("");
  const [whatIf, setWhatIf] = useState<{ storage_gb: number; battery_mah: number } | null>(null);
  const [simulated, setSimulated] = useState<FairPrice | null>(null);

  useEffect(() => {
    setPhone(null);
    setSimulated(null);
    api
      .phone(id)
      .then((p) => {
        setPhone(p);
        setWhatIf({ storage_gb: p.storage_gb, battery_mah: Number(p.specs.battery_mah) || 5000 });
      })
      .catch((e) => setError(e.message));
  }, [id]);

  useEffect(() => {
    if (!phone || !whatIf) return;
    if (whatIf.storage_gb === phone.storage_gb && whatIf.battery_mah === phone.specs.battery_mah) {
      setSimulated(null);
      return;
    }
    const timer = setTimeout(() => api.estimate(id, whatIf).then(setSimulated), 250);
    return () => clearTimeout(timer);
  }, [whatIf, phone, id]);

  if (error) return <p className="error">{error}</p>;
  if (!phone || !whatIf) return <p className="muted">Chargement…</p>;
  const fair = phone.fair_price;
  const maxEffect = Math.max(...fair.factors.map((f) => Math.abs(f.effect_pct)), 1);

  return (
    <div className="phone-page">
      <section className="card">
        <div className="phone-head">
          <div>
            <h1>{phone.name}</h1>
            <PhoneSubtitle phone={phone} />
          </div>
          <PriceTag phone={phone} />
        </div>
        <p className="muted">
          Prix de lancement : {phone.price_local.toLocaleString("fr-FR")} {phone.currency} ({phone.market})
          {phone.price_is_estimate && ", transposé au marché européen par le modèle"}.{" "}
          <a href={phone.url} target="_blank" rel="noreferrer">
            Fiche PhoneDB
          </a>
        </p>
        <ul className="specs">
          {Object.entries(phone.specs)
            .filter(([k, v]) => v !== null && SPEC_LABELS[k])
            .map(([k, v]) => (
              <li key={k}>{SPEC_LABELS[k](v as string | number | boolean)}</li>
            ))}
        </ul>
        <div className="scores">
          {USES.map((u) => (
            <ScoreBar key={u} use={u} value={phone.scores[u]} />
          ))}
        </div>
      </section>

      <section className="card">
        <h2>Prix attendu en Europe</h2>
        <p className="big">{euros(fair.predicted_eur)}</p>
        <p className="muted">
          Pour ces caractéristiques, le modèle attend un prix de lancement entre {euros(fair.low_eur)} et{" "}
          {euros(fair.high_eur)} (intervalle à 80 %).
        </p>
        <h3>Ce qui pèse sur ce prix</h3>
        <ul className="factors">
          {fair.factors.map((f) => (
            <li key={f.feature}>
              <span>
                {f.label}
                {factorValue(f.feature, f.value) && <span className="muted"> ({factorValue(f.feature, f.value)})</span>}
              </span>
              <span className="effect">
                <span
                  className={f.effect_pct >= 0 ? "up" : "down"}
                  style={{ width: `${(Math.abs(f.effect_pct) / maxEffect) * 100}%` }}
                />
              </span>
              <span className={`pct ${f.effect_pct >= 0 ? "up" : "down"}`}>
                {f.effect_pct >= 0 ? "+" : ""}
                {f.effect_pct.toFixed(0)} %
              </span>
            </li>
          ))}
        </ul>

        <h3>Et si…</h3>
        <div className="what-if">
          <label>
            Stockage
            <select
              value={whatIf.storage_gb}
              onChange={(e) => setWhatIf({ ...whatIf, storage_gb: Number(e.target.value) })}
            >
              {[...new Set([...STORAGES, phone.storage_gb])]
                .sort((a, b) => a - b)
                .map((s) => (
                  <option key={s} value={s}>
                    {storage(s)}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Batterie (mAh)
            <input
              type="number"
              step={500}
              min={2000}
              max={10000}
              value={whatIf.battery_mah}
              onChange={(e) => setWhatIf({ ...whatIf, battery_mah: Number(e.target.value) })}
            />
          </label>
          <span className="simulated">
            {simulated ? (
              <>
                → <strong>{euros(simulated.predicted_eur)}</strong>{" "}
                <span className="muted">
                  ({simulated.predicted_eur >= fair.predicted_eur ? "+" : ""}
                  {euros(simulated.predicted_eur - fair.predicted_eur)})
                </span>
              </>
            ) : (
              <span className="muted">modifiez une valeur</span>
            )}
          </span>
        </div>
      </section>
    </div>
  );
}

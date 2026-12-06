export const USES = ["photo", "batterie", "performance", "ecran", "compact", "resistance"] as const;
export type Use = (typeof USES)[number];

export const USE_LABELS: Record<Use, string> = {
  photo: "Photo",
  batterie: "Autonomie",
  performance: "Performances",
  ecran: "Écran",
  compact: "Compacité",
  resistance: "Résistance",
};

export type Need = {
  budget_min: number | null;
  budget_max: number | null;
  os: "android" | "ios" | null;
  brands: string[];
  excluded_brands: string[];
  priorities: Partial<Record<Use, number>>;
  five_g: boolean;
  nfc: boolean;
  wireless_charging: boolean;
  water_resistant: boolean;
  min_storage_gb: number | null;
};

export type Phone = {
  id: string;
  name: string;
  brand: string;
  os: string;
  released: string;
  storage_gb: number;
  ram_gb: number;
  price_europe_eur: number;
  price_is_estimate: boolean;
  market: string;
  price_local: number;
  currency: string;
  price_ratio: number;
  url: string;
  scores: Record<Use, number>;
  reasons: string[];
};

export type Factor = { feature: string; label: string; value: string | number | boolean | null; effect_pct: number };
export type FairPrice = { predicted_eur: number; low_eur: number; high_eur: number; factors: Factor[] };
export type PhoneDetail = Phone & { specs: Record<string, string | number | boolean | null>; fair_price: FairPrice };

export type Recommendation = {
  need: Need;
  parser: string;
  relaxed: { reason: string; cheapest_eur: number } | null;
  phones: Phone[];
};

export type ModelRow = {
  model: string;
  median_abs_pct_error: number;
  mean_abs_error_eur: number;
  within_20_pct: number;
  r2_log: number;
};
export type ModelInfo = {
  catalogue: number;
  parser: string;
  report: { date: string; test: ModelRow[]; interval_log: [number, number]; importance: [string, number][] } | null;
};

async function call<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(typeof data.detail === "string" ? data.detail : `Erreur ${response.status}`);
  }
  return response.json();
}

export const api = {
  recommend: (text: string) => call<Recommendation>("/recommend", { text }),
  phone: (id: string) => call<PhoneDetail>(`/phones/${id}`),
  estimate: (id: string, change: Record<string, number | boolean>) =>
    call<FairPrice>(`/phones/${id}/estimate`, change),
  model: () => call<ModelInfo>("/model"),
};

export const euros = (x: number) => `${Math.round(x).toLocaleString("fr-FR")} €`;
export const storage = (gb: number) => (gb >= 1000 ? `${Math.round(gb / 1000)} To` : `${Math.round(gb)} Go`);

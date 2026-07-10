// API client + shared types for the Between the Lines backend.

export const API_BASE =
  (import.meta.env.VITE_API_BASE as string | undefined) ?? "http://localhost:8003";

export interface CompanySummary {
  ticker: string;
  name: string;
  cik: number;
  n_periods: number;
  latest_filing_date: string | null;
  latest_tone: number | null;
  latest_hedge_density: number | null;
  latest_eps_surprise_pct: number | null;
  hedge_density_delta: number | null;
  hedge_density_trend: "rising" | "falling" | "flat" | "insufficient_data";
}

export interface PeriodTone {
  accession_number: string;
  filing_date: string;
  report_date: string | null;
  source_url: string;
  document_title: string | null;
  char_count: number;
  tone: number;
  finbert_positive: number;
  finbert_negative: number;
  finbert_neutral: number;
  hedge_density: number;
  eps_estimate: number | null;
  eps_actual: number | null;
  eps_surprise_pct: number | null;
  eps_match_date: string | null;
}

export interface CorrelationSummary {
  n_pairs: number;
  tone_vs_next_surprise_r: number | null;
  hedge_density_vs_next_surprise_r: number | null;
  note: string;
}

export interface CompanyDetail extends CompanySummary {
  periods: PeriodTone[];
  correlation: CorrelationSummary;
}

export interface Quote {
  speaker: string;
  title: string;
  quote: string;
}

export interface HedgeMatchSpan {
  phrase: string;
  category: string;
  start: number;
  end: number;
}

export interface AnnotatedText {
  text: string;
  matches: HedgeMatchSpan[];
  hedge_count: number;
  word_count: number;
  hedge_density: number;
}

export interface ExcerptDocument {
  source_type: "edgar_live" | "curated_sample";
  ticker: string;
  filing_date: string | null;
  source_url: string | null;
  source_label: string | null;
  document_title: string | null;
  tone: number | null;
  hedge_density: number | null;
  quotes: Quote[];
  annotated: AnnotatedText;
}

export interface ExcerptsResponse {
  ticker: string;
  live_count: number;
  curated_count: number;
  excerpts: ExcerptDocument[];
}

export interface AlertItem {
  ticker: string;
  name: string;
  filing_date: string;
  previous_filing_date: string;
  hedge_density_current: number;
  hedge_density_previous: number;
  hedge_density_delta: number;
  latest_eps_surprise_pct: number | null;
}

export interface Meta {
  source: string;
  generated_utc: string;
  finbert_model: string;
  match_window_days: number;
  companies_covered: number;
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} on ${path}`);
  return res.json() as Promise<T>;
}

export const api = {
  companies: () => get<CompanySummary[]>("/api/companies"),
  company: (ticker: string) => get<CompanyDetail>(`/api/companies/${ticker}`),
  excerpts: (ticker: string) => get<ExcerptsResponse>(`/api/companies/${ticker}/excerpts`),
  alerts: () => get<AlertItem[]>("/api/companies/alerts"),
  meta: () => get<Meta>("/api/meta"),
};

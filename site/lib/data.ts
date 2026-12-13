// Typed access to the exported JSON snapshots (site/public/data). No numbers are typed by hand.
import backtestJson from "@/public/data/backtest.json";
import pharmacistsJson from "@/public/data/pharmacists.json";
import recallJson from "@/public/data/recall_demo.json";
import signalLabJson from "@/public/data/signal_lab.json";

export interface Rate {
  hits: number;
  n: number;
  value: number | null;
  ci95: number[] | null;
}

export interface SignalRow {
  signal: string;
  label: string;
  events: Rate;
  controls: Rate;
  delta: number | null;
  delta_ci95: number[] | null;
  permutation_p: number | null;
  holm_p: number | null;
}

export interface Source {
  file: string;
  git_commit: string | null;
  git_tree_clean: boolean | null;
  generated_at_utc: string | null;
}

export interface LeadTime {
  n: number;
  median_weeks: number | null;
  ci95: number[] | null;
}

export interface Backtest {
  kind: string;
  caveats: string[];
  sources: Source[];
  headline: {
    events: number;
    controls: number;
    composite: SignalRow;
    decision: string;
    minimum_detectable_delta: number | null;
    lead_time_data_date: LeadTime;
    lead_time_availability_adjusted: LeadTime;
    lead_time_caveat: string;
  };
  signals: SignalRow[];
  informative_signals: string[];
  sensitivity: {
    analysis_id: string;
    description: string;
    decision: string | null;
    composite_delta: number | null;
    composite_delta_ci95: number[] | null;
    changed_conclusions: string[];
  }[];
  posthoc: {
    label: string;
    s4_corrected: Record<string, { s4: SignalRow; composite: SignalRow; decision: string }>;
    s5_symmetric: Record<string, { definition: string; s5: SignalRow }>;
  };
}

export interface FamilyWise {
  replicates: number;
  with_any_alarm: number;
  rate: number;
  ci95: number[];
  fails_20_percent_rule?: boolean | null;
}

export interface Detection {
  scenario: string;
  effect_size: number;
  population: number;
  churn: string;
  method: string;
  detection_rate: number;
  detection_ci95: number[];
  replicates: number;
  median_weeks_to_detection: number | null;
}

export interface SignalLab {
  kind: string;
  plan_version: string;
  caveats: string[];
  sources: Source[];
  manufacturers: string[];
  molecules: string[];
  methods: Record<string, string>;
  no_defect_family_wise: Record<string, FamilyWise>;
  acceptance: { target: number; composite_detection: Record<string, number>; met: boolean };
  detection: Detection[];
}

export interface RecallDemo {
  kind: string;
  caveats: string[];
  sources: Source[];
  recall: { recall_id: string; ndcs: string[]; classification: string; initiation_week: number };
  data: { members: number; pharmacies: number; fills: number };
  affected_members: number;
  affected_pharmacies: number;
  alternatives: { ndc: string; manufacturer: string; molecule: string; te_code: string }[];
  time_to_list_seconds: number;
  outreach: {
    items: number;
    status: string[];
    by_language: Record<string, number>;
    english_readability: Record<string, number> | null;
    translation_review: Record<string, string | null>;
  };
}

export interface Card {
  summary: string;
  indicator: string;
  detail: string;
  source: { label: string; url: string };
}

export interface Pharmacists {
  kind: string;
  caveats: string[];
  sources: Source[];
  manufacturers: string[];
  service: { base_url: string; discovery_url: string; service_url: string; hook: string };
  discovery: { services: { hook: string; id: string; title: string; description: string }[] };
  examples: { label: string; code_system: string; code: string; cards: Card[] }[];
  sandbox_check: {
    pass: boolean;
    generated_at_utc: string;
    checks: {
      order: string;
      hook: string | null;
      coding: { system: string; code: string; display: string } | null;
      cards: { summary: string; indicator: string }[];
      expected_cards: number;
      pass: boolean;
    }[];
  };
}

export const backtest = backtestJson as unknown as Backtest;
export const signalLab = signalLabJson as unknown as SignalLab;
export const recallDemo = recallJson as unknown as RecallDemo;
export const pharmacists = pharmacistsJson as unknown as Pharmacists;

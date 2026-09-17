// Shared types mirroring the FastAPI response contracts.

export interface PredictionOut {
  probability?: number;
  value?: number;
  horizon_minutes: number;
  top_factors: { feature: string; contribution: number }[];
  model_version: string;
}

export interface ZoneRisk {
  overall: number;
  level: string;
  sub_risks: Record<string, number>;
  contributions: Record<string, number>;
}

export interface Zone {
  zone_id: string;
  name: string;
  lat: number;
  lng: number;
  congestion: number;
  speed: number;
  volume: number;
  condition: string;
  rainfall: number;
  temperature: number;
  requests_30m: number;
  active_incidents: number;
  risk: ZoneRisk;
  predictions: { congestion?: PredictionOut; demand?: PredictionOut };
}

export interface Hospital {
  hospital_id: number;
  name: string;
  zone_id: string;
  total_beds: number;
  occupied_beds: number;
  emergency_capacity: number;
  emergency_occupancy: number;
  occupancy_ratio: number;
  predicted_ratio?: number;
}

export interface Ambulance {
  code: string;
  zone_id: string;
  status: string;
  lat: number;
  lng: number;
}

export interface Incident {
  id: number;
  zone_id: string;
  type: string;
  severity: string;
  status: string;
  started_at: string;
  ends_at?: string;
  blockage?: number;
}

export interface Recommendation {
  id?: number;
  timestamp?: string;
  zone_id?: string | null;
  recommendation_type: string;
  priority: string;
  action: string;
  reason: string;
  expected_impact?: string;
  status?: string;
}

export interface Anomaly {
  zone_id?: string | null;
  hospital_id?: number;
  recommendation_type: string;
  observed: number;
  expected: number;
  score: number;
  reason: string;
}

export interface FeedItem {
  time: string;
  kind: string;
  text: string;
}

export interface Overview {
  generated_at: string;
  sim_time: string;
  cycle: number;
  model_trained: boolean;
  solver: string;
  kpis: {
    overall_risk: number;
    overall_level: string;
    avg_congestion_prediction: number;
    demand_next_30m_city: number;
    hospital_load_avg: number;
  };
  zones: Zone[];
  hospitals: Hospital[];
  ambulances: Ambulance[];
  incidents: Incident[];
  anomalies: Anomaly[];
  recommendations: Recommendation[];
  allocation: {
    solver: string;
    assignments: {
      emergency_id: number; zone_id?: string; severity: string;
      ambulance_code: string; eta_minutes: number; hospital_name?: string;
      hospital_eta_minutes?: number | null;
    }[];
    unassigned: { emergency_id: number; zone_id?: string; severity: string; reason: string }[];
  } | null;
  feed: FeedItem[];
  disclaimer: string;
}

export interface WhatIfResult {
  inputs: { rain_pct: number; traffic_pct: number; closures: number; demand_pct: number; zone_id: string | null };
  before: Record<string, { congestion_probability: number; demand_next_30m: number; risk: number; level: string; sub_risks: Record<string, number> }>;
  after: Record<string, { congestion_probability: number; demand_next_30m: number; risk: number; level: string; sub_risks: Record<string, number> }>;
  recommendations_after: Recommendation[];
  disclaimer: string;
}

export interface ModelReport {
  task: string;
  label: string;
  features: string[];
  rows: number;
  positive_rate?: number;
  candidates: Record<string, Record<string, number | null>>;
  selected: string;
  selection_rationale: string;
  global_importance: { feature: string; importance: number }[];
  decision_thresholds?: Record<string, number>;
}

export interface ModelPerformance {
  trained: boolean;
  congestion?: ModelReport;
  demand?: ModelReport;
  hospital?: ModelReport;
  anomaly?: Record<string, unknown>;
  trained_at?: string;
  note?: string;
}

export interface AssistantResult {
  question: string;
  answer: string;
  grounded_in: string[];
  llm_mode: boolean;
}

// Mirrors app/contracts.py. When a field changes there, change it here.

/** UTM<zone>N, UTM<zone>N_SHORT, ITM or WGS84 (app/contracts.py). */
export type Grid = string;
/** core: Israel, Judea and Samaria, Gaza. extended: Lebanon, Syria, Jordan, Egypt. */
export type Area = "core" | "extended";
export type TimeSource = "text" | "text_clock" | "insert_time" | "none";
export type Precision = "minute" | "hour" | "part_of_day" | "day" | "unknown";

export interface Coordinate {
  raw: string;
  grid: Grid;
  lat: number;
  lon: number;
  easting: number | null;
  northing: number | null;
  area: Area;
  warnings: string[];
}

export interface Reading {
  order: "as_written" | "swapped";
  grid: Grid;
  lat: number;
  lon: number;
  easting: number | null;
  northing: number | null;
  area: Area | null;
  in_region: boolean;
  chosen?: boolean;
}

export interface CoordinateStep {
  source: "text" | "model";
  raw: string;
  kept: boolean;
  note: string;
  readings: Reading[];
}

export interface ModelCall {
  model: string;
  rung: string;
  attempts: number;
  seconds: number;
  prompt_tokens: number;
  completion_tokens: number;
  reasoning_content: string | null;
  reply: Record<string, unknown>;
}

export type Mode = "auto" | "rules" | "model";

export interface Escalation {
  code: "relative_time" | "several_clocks" | "coordinate_hint" | "ambiguous_coordinate" | "forced";
  evidence: string;
}

export interface Trace {
  anchor: string;
  /** Rules or model, and why, in Hebrew. */
  decision: string[];
  /** Null when the model was not called. */
  system_prompt: string | null;
  user_turn: string | null;
  model: ModelCall | null;
  time_steps: string[];
  coordinate_steps: CoordinateStep[];
}

export interface Extraction {
  content: string;
  insert_time: string | null;
  event_time: string | null;
  time: {
    value: string | null;
    source: TimeSource;
    expression: string | null;
    precision: Precision;
    warnings: string[];
  };
  location: {
    coordinates: Coordinate[];
    geo_wkt: string | null;
    location_text: string | null;
  };
  reasoning: string | null;
  method: "rules" | "model";
  escalated_because: Escalation[];
  /** mode=rules only: the report needs the model. */
  needs_model: boolean;
  warnings: string[];
  trace?: Trace | null;
}

export interface Health {
  database: boolean;
  model: string;
  model_url: string;
}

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
  /** Always set: UTM north, whatever grid the report used. */
  utm_zone: number;
  utm_easting: number;
  utm_northing: number;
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

export interface Trace {
  anchor: string;
  system_prompt: string;
  user_turn: string;
  model: ModelCall;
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
  warnings: string[];
  trace?: Trace | null;
}

export interface Health {
  database: boolean;
  model: string;
  model_url: string;
}

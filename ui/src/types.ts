// Mirrors app/contracts.py. When a field changes there, change it here.

export type Grid = "UTM36N" | "UTM36N_SHORT" | "ITM" | "WGS84";
export type TimeSource = "text" | "text_clock" | "insert_time" | "none";
export type Precision = "minute" | "hour" | "part_of_day" | "day" | "unknown";

export interface Coordinate {
  raw: string;
  grid: Grid;
  lat: number;
  lon: number;
  easting: number | null;
  northing: number | null;
  warnings: string[];
}

export interface Reading {
  order: "as_written" | "swapped";
  grid: Grid;
  lat: number;
  lon: number;
  easting: number | null;
  northing: number | null;
  in_region: boolean;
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

export interface Sample {
  id: string;
  title: string;
  description: string;
  task: string;
  files: string[];
}

export interface ServerConfig {
  live_enabled: boolean;
  live_requires_code: boolean;
  uploads_enabled: boolean;
  model: string;
  max_steps: number;
}

export interface TestSummary {
  passed: number;
  failed: number;
  errors: number;
  ok: boolean;
  timed_out: boolean;
}

export interface TestRun extends TestSummary {
  exit_code: number;
  duration_s: number;
  output: string;
}

interface BaseEvent {
  seq: number;
  ts: number;
}

export type AgentEvent =
  | (BaseEvent & { type: "status"; message: string })
  | (BaseEvent & { type: "message"; text: string })
  | (BaseEvent & { type: "thinking"; text: string })
  | (BaseEvent & {
      type: "tool";
      tool: string;
      input: Record<string, unknown>;
      output: string;
      is_error: boolean;
      duration_s: number;
      tests?: TestSummary;
    });

export type RunStatus = "queued" | "running" | "succeeded" | "failed" | "error";

export interface Run {
  id: string;
  task: string;
  mode: "demo" | "claude";
  source: string;
  status: RunStatus;
  created_at: number;
  finished_at: number | null;
  plan: string[];
  events: AgentEvent[];
  event_count: number;
  diff: string;
  changed_files: string[];
  tests_before: TestRun | null;
  tests_after: TestRun | null;
  summary: string;
  error: string;
  steps: number;
  usage: { input_tokens: number; output_tokens: number };
}

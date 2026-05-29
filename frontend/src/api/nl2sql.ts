import api from "./client";

export interface NL2SQLResponse {
  answer: string;
  sql_queries: string[];
  plan_steps: Array<{
    step_id: number;
    description: string;
    tool_name: string;
    tool_args: Record<string, unknown>;
    depends_on: number[];
    status: string;
    sql?: string;
  }>;
}

// ── Tables ──
export function listTables(): Promise<{ result: string[] }> {
  return api.get("/nl2sql/tables").then((r) => r.data);
}

export function describeTable(name: string): Promise<{
  table: string;
  result: Array<[number, string, string, number, string | null, number]>;
}> {
  return api.get(`/nl2sql/tables/${encodeURIComponent(name)}`).then((r) => r.data);
}

// ── Chat ──
export function queryData(
  message: string,
  safeMode: boolean = true
): Promise<NL2SQLResponse> {
  return api
    .post("/nl2sql/chat", { message, safe_mode: safeMode })
    .then((r) => r.data);
}

export function confirmQuery(message: string): Promise<NL2SQLResponse> {
  return api
    .post("/nl2sql/chat/confirm", { message, safe_mode: false })
    .then((r) => r.data);
}

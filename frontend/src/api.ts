import type { Run, Sample, ServerConfig } from "./types";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof body?.detail === "string" ? body.detail : `Request failed (${res.status})`;
    throw new Error(detail);
  }
  return body as T;
}

export const api = {
  config: () => request<ServerConfig>("/api/config"),
  samples: () => request<Sample[]>("/api/samples"),
  sampleFile: (id: string, path: string) =>
    request<{ path: string; content: string }>(`/api/samples/${id}/files/${path}`),
  startRun: (body: { sample_id: string; mode: "demo" | "claude"; task?: string; access_code?: string }) =>
    request<Run>("/api/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  startUploadRun: (file: File, task: string, accessCode: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("task", task);
    if (accessCode) form.append("access_code", accessCode);
    return request<Run>("/api/runs/upload", { method: "POST", body: form });
  },
  getRun: (id: string, since = 0) => request<Run>(`/api/runs/${id}?since=${since}`),
};

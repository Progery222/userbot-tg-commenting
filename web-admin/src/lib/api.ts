import type {
  Account,
  AccountSession,
  ClientProfile,
  ApprovalTask,
  Draft,
  PublishJob,
  ProxyItem,
  Scenario,
  Target,
  Cooldown,
  EventItem,
  WorkerHealth,
} from "@/types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

function getToken(): string {
  return localStorage.getItem("adminToken") ?? "";
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Admin-Token": token,
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed: ${response.status}`);
  }
  if (response.status === 204) {
    return {} as T;
  }
  return response.json() as Promise<T>;
}

export async function loadAllData() {
  const token = getToken();
  if (!token) {
    throw new Error("No admin token");
  }
  const [
    accounts,
    sessions,
    profiles,
    approvalTasks,
    drafts,
    publishJobs,
    proxies,
    scenarios,
    targets,
    cooldowns,
    events,
    workerHealth,
  ] = await Promise.all([
    apiFetch<Account[]>("/accounts"),
    apiFetch<AccountSession[]>("/account-sessions"),
    apiFetch<ClientProfile[]>("/client-profiles"),
    apiFetch<ApprovalTask[]>("/approval-tasks"),
    apiFetch<Draft[]>("/drafts"),
    apiFetch<PublishJob[]>("/publish-jobs"),
    apiFetch<ProxyItem[]>("/proxies"),
    apiFetch<Scenario[]>("/scenarios"),
    apiFetch<Target[]>("/targets"),
    apiFetch<Cooldown[]>("/flood-cooldowns"),
    apiFetch<EventItem[]>("/events"),
    apiFetch<WorkerHealth>("/health/workers"),
  ]);
  return {
    accounts,
    sessions,
    profiles,
    approvalTasks,
    drafts,
    publishJobs,
    proxies,
    scenarios,
    targets,
    cooldowns,
    events,
    workerHealth,
  };
}

export type AppData = Awaited<ReturnType<typeof loadAllData>>;

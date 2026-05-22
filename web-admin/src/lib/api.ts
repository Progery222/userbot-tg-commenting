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

/** Same-origin /api in dev (Vite proxy) or full URL if set. Matches API_PORT 8088 by default. */
export const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim() || "/api";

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

// Browser parallel-connection limits + transient TCP issues mean any of the 12
// loadAllData() requests can fail individually. With Promise.all that takes
// down the whole dashboard. Use allSettled and fall back to empty/null for
// failed slices so the UI degrades gracefully instead of dying.
function settled<T>(p: PromiseSettledResult<T>, fallback: T): T {
  return p.status === "fulfilled" ? p.value : fallback;
}

export async function loadAllData() {
  const token = getToken();
  if (!token) {
    throw new Error("No admin token");
  }
  const results = await Promise.allSettled([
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
  const accountsResult = results[0] as PromiseSettledResult<Account[]>;
  if (accountsResult.status === "rejected") {
    const r = accountsResult.reason;
    throw r instanceof Error ? r : new Error(String(r));
  }
  return {
    accounts: accountsResult.value,
    sessions: settled(results[1] as PromiseSettledResult<AccountSession[]>, []),
    profiles: settled(results[2] as PromiseSettledResult<ClientProfile[]>, []),
    approvalTasks: settled(results[3] as PromiseSettledResult<ApprovalTask[]>, []),
    drafts: settled(results[4] as PromiseSettledResult<Draft[]>, []),
    publishJobs: settled(results[5] as PromiseSettledResult<PublishJob[]>, []),
    proxies: settled(results[6] as PromiseSettledResult<ProxyItem[]>, []),
    scenarios: settled(results[7] as PromiseSettledResult<Scenario[]>, []),
    targets: settled(results[8] as PromiseSettledResult<Target[]>, []),
    cooldowns: settled(results[9] as PromiseSettledResult<Cooldown[]>, []),
    events: settled(results[10] as PromiseSettledResult<EventItem[]>, []),
    workerHealth: settled(
      results[11] as PromiseSettledResult<WorkerHealth>,
      {
        connected_accounts: 0,
        running_listeners: 0,
        tracked_channels: 0,
        queued_publish_jobs: 0,
        pending_approval_tasks: 0,
        revoked_accounts: 0,
        accounts_in_cooldown: 0,
      } as WorkerHealth,
    ),
  };
}

export type AppData = Awaited<ReturnType<typeof loadAllData>>;

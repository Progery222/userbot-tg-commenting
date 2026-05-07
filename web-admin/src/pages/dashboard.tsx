import { useApp } from "@/components/app-provider";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import {
  Users,
  Globe,
  FileText,
  Clock,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Activity,
  Zap,
  CalendarClock,
  ArrowUpRight,
  ShieldAlert,
} from "lucide-react";

function KpiCard({
  title,
  value,
  subtitle,
  icon: Icon,
  status,
  statusText,
}: {
  title: string;
  value: number | string;
  subtitle?: string;
  icon: React.ElementType;
  status?: "healthy" | "warning" | "error" | "neutral";
  statusText?: string;
}) {
  const statusStyles = {
    healthy: "text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/30",
    warning: "text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/30",
    error: "text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-950/30",
    neutral: "text-muted-foreground bg-muted",
  };

  const iconStatusStyles = {
    healthy: "text-emerald-600 dark:text-emerald-400",
    warning: "text-amber-600 dark:text-amber-400",
    error: "text-red-600 dark:text-red-400",
    neutral: "text-muted-foreground",
  };

  return (
    <Card className="relative overflow-hidden transition-all hover:shadow-md">
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">
          {title}
        </CardTitle>
        <div className={cn("rounded-md p-2", statusStyles[status ?? "neutral"])}>
          <Icon className={cn("h-4 w-4", iconStatusStyles[status ?? "neutral"])} />
        </div>
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold tracking-tight">{value}</div>
        {subtitle && (
          <p className="text-xs text-muted-foreground mt-1">{subtitle}</p>
        )}
        {statusText && (
          <div className="mt-2 flex items-center gap-1.5 text-xs">
            {status === "healthy" && <CheckCircle2 className="h-3 w-3 text-emerald-600 dark:text-emerald-400" />}
            {status === "warning" && <AlertTriangle className="h-3 w-3 text-amber-600 dark:text-amber-400" />}
            {status === "error" && <XCircle className="h-3 w-3 text-red-600 dark:text-red-400" />}
            <span
              className={cn(
                status === "healthy" && "text-emerald-600 dark:text-emerald-400",
                status === "warning" && "text-amber-600 dark:text-amber-400",
                status === "error" && "text-red-600 dark:text-red-400",
                status === "neutral" && "text-muted-foreground"
              )}
            >
              {statusText}
            </span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function EventLevelBadge({ level }: { level: string }) {
  const styles: Record<string, string> = {
    error: "bg-red-100 text-red-700 dark:bg-red-950/50 dark:text-red-400",
    warn: "bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-400",
    warning: "bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-400",
    info: "bg-blue-100 text-blue-700 dark:bg-blue-950/50 dark:text-blue-400",
    debug: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-400",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium",
        styles[level.toLowerCase()] ?? styles.info
      )}
    >
      {level}
    </span>
  );
}

function JobStatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    pending: "bg-blue-100 text-blue-700 dark:bg-blue-950/50 dark:text-blue-400",
    running: "bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-400",
    completed: "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400",
    failed: "bg-red-100 text-red-700 dark:bg-red-950/50 dark:text-red-400",
    cancelled: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-400",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium",
        styles[status.toLowerCase()] ?? styles.pending
      )}
    >
      {status}
    </span>
  );
}

export function DashboardPage() {
  const { data, loading, error } = useApp();

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex items-center gap-2 text-muted-foreground">
          <Activity className="h-5 w-5 animate-spin" />
          <span className="text-sm font-medium">Loading dashboard...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-96 items-center justify-center">
        <Card className="max-w-md border-red-200 dark:border-red-900">
          <CardHeader>
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-red-600 dark:text-red-400" />
              <CardTitle className="text-red-600 dark:text-red-400">Error loading data</CardTitle>
            </div>
            <CardDescription>{error}</CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex h-96 items-center justify-center text-muted-foreground">
        <span className="text-sm font-medium">No data available. Set your admin token to get started.</span>
      </div>
    );
  }

  const {
    accounts,
    drafts,
    publishJobs,
    proxies,
    scenarios,
    cooldowns,
    events,
    workerHealth,
    approvalTasks,
  } = data;

  const revokedAccounts = workerHealth?.revoked_accounts ?? 0;
  const accountsInCooldownTotal = workerHealth?.accounts_in_cooldown ?? 0;

  const activeAccountsCount = workerHealth?.connected_accounts ?? 0;
  const totalAccountsCount = accounts.length;
  const enabledProxies = proxies.filter((p) => p.enabled).length;
  const totalProxies = proxies.length;
  const pendingDrafts = drafts.filter(
    (d) => d.status === "pending" || d.status === "draft"
  ).length;
  const pendingApprovals = approvalTasks.filter(
    (t) => t.status === "pending"
  ).length;
  const activeCooldowns = cooldowns.length;
  const recentEvents = [...events]
    .sort(
      (a, b) =>
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    )
    .slice(0, 10);
  const activeScenarios = scenarios.filter(
    (s) => s.account_ids.length > 0 && s.channel_ids.length > 0
  );
  const recentJobs = [...publishJobs]
    .sort(
      (a, b) =>
        new Date(b.not_before).getTime() - new Date(a.not_before).getTime()
    )
    .slice(0, 10);

  const accountsStatus: "healthy" | "warning" | "error" =
    activeAccountsCount === totalAccountsCount && totalAccountsCount > 0
      ? "healthy"
      : activeAccountsCount > 0
        ? "warning"
        : totalAccountsCount > 0
          ? "error"
          : "warning";

  const proxiesStatus: "healthy" | "warning" | "error" =
    enabledProxies === totalProxies && totalProxies > 0
      ? "healthy"
      : enabledProxies > 0
        ? "warning"
        : totalProxies > 0
          ? "error"
          : "warning";

  const draftsStatus: "healthy" | "warning" =
    pendingDrafts > 0 || pendingApprovals > 0 ? "warning" : "healthy";

  const cooldownsStatus: "healthy" | "warning" | "error" =
    activeCooldowns > 3 ? "error" : activeCooldowns > 0 ? "warning" : "healthy";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Overview of your userbot stand health and activity.
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          title="Active Accounts"
          value={activeAccountsCount}
          subtitle={`of ${totalAccountsCount} total accounts`}
          icon={Users}
          status={accountsStatus}
          statusText={
            activeAccountsCount === totalAccountsCount && totalAccountsCount > 0
              ? "All connected"
              : `${totalAccountsCount - activeAccountsCount} disconnected`
          }
        />
        <KpiCard
          title="Proxies Status"
          value={`${enabledProxies}/${totalProxies}`}
          subtitle={totalProxies > 0 ? `${totalProxies - enabledProxies} disabled` : "No proxies configured"}
          icon={Globe}
          status={proxiesStatus}
          statusText={
            enabledProxies === totalProxies && totalProxies > 0
              ? "All enabled"
              : `${totalProxies - enabledProxies} disabled`
          }
        />
        <KpiCard
          title="Pending Drafts"
          value={pendingDrafts + pendingApprovals}
          subtitle={`${pendingDrafts} drafts, ${pendingApprovals} approvals`}
          icon={FileText}
          status={draftsStatus}
          statusText={
            pendingDrafts > 0 || pendingApprovals > 0
              ? `${pendingDrafts + pendingApprovals} require attention`
              : "All clear"
          }
        />
        <KpiCard
          title="Flood Cooldowns"
          value={activeCooldowns}
          subtitle={activeCooldowns > 0 ? "Active rate limits" : "No active cooldowns"}
          icon={Clock}
          status={cooldownsStatus}
          statusText={
            activeCooldowns > 0
              ? `${activeCooldowns} account${activeCooldowns > 1 ? "s" : ""} in cooldown`
              : "No cooldowns"
          }
        />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <KpiCard
          title="Revoked accounts"
          value={revokedAccounts}
          subtitle="Sessions failed auth permanently"
          icon={ShieldAlert}
          status={revokedAccounts > 0 ? "error" : "healthy"}
        />
        <KpiCard
          title="Accounts in cooldown (status)"
          value={accountsInCooldownTotal}
          subtitle="From worker health / DB"
          icon={CalendarClock}
          status={accountsInCooldownTotal > 0 ? "warning" : "healthy"}
        />
      </div>

      {/* Connected accounts quick-view */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Users className="h-4 w-4 text-primary" />
            Connected accounts
          </CardTitle>
          <CardDescription>
            Live Telegram sessions registered in the stand.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {accounts.length === 0 ? (
            <div className="text-sm text-muted-foreground">No accounts yet.</div>
          ) : (
            <div className="space-y-2">
              {accounts.map((acc) => (
                <div
                  key={acc.id}
                  className="flex items-center justify-between rounded-md border px-3 py-2"
                >
                  <div className="flex flex-col">
                    <span className="font-medium">{acc.label}</span>
                    <span
                      className="text-xs text-muted-foreground font-mono cursor-pointer select-all"
                      title="Tap to copy"
                      onClick={() => navigator.clipboard?.writeText(acc.phone_number)}
                    >
                      {acc.phone_number}
                    </span>
                  </div>
                  <Badge
                    variant={acc.status === "connected" ? "default" : "outline"}
                    className={
                      acc.status === "connected"
                        ? "bg-emerald-600/10 text-emerald-700 dark:text-emerald-400"
                        : ""
                    }
                  >
                    {acc.status}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Middle section: Events + Scenarios */}
      <div className="grid gap-4 lg:grid-cols-3">
        {/* Recent Events */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Zap className="h-4 w-4 text-primary" />
                  Recent Events
                </CardTitle>
                <CardDescription>Last {recentEvents.length} system events</CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            {recentEvents.length === 0 ? (
              <div className="flex h-32 items-center justify-center text-sm text-muted-foreground">
                No events recorded
              </div>
            ) : (
              <div className="space-y-3">
                {recentEvents.map((event) => (
                  <div
                    key={event.id}
                    className="flex items-start justify-between gap-4 rounded-lg border p-3 transition-colors hover:bg-muted/50"
                  >
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <EventLevelBadge level={event.level} />
                        <span className="text-xs text-muted-foreground font-medium">
                          {event.event_type}
                        </span>
                      </div>
                      <p className="text-sm text-foreground truncate">{event.message}</p>
                    </div>
                    <span className="text-xs text-muted-foreground whitespace-nowrap">
                      {new Date(event.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Active Scenarios */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ArrowUpRight className="h-4 w-4 text-primary" />
              Active Scenarios
            </CardTitle>
            <CardDescription>
              {activeScenarios.length} of {scenarios.length} scenarios configured
            </CardDescription>
          </CardHeader>
          <CardContent>
            {activeScenarios.length === 0 ? (
              <div className="flex h-32 items-center justify-center text-sm text-muted-foreground">
                No active scenarios
              </div>
            ) : (
              <div className="space-y-3">
                {activeScenarios.slice(0, 6).map((scenario) => (
                  <div
                    key={scenario.id}
                    className="flex items-center justify-between rounded-lg border p-3 transition-colors hover:bg-muted/50"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium truncate">{scenario.name}</p>
                      <p className="text-xs text-muted-foreground">
                        {scenario.account_ids.length} account
                        {scenario.account_ids.length !== 1 ? "s" : ""} ·{" "}
                        {scenario.channel_ids.length} channel
                        {scenario.channel_ids.length !== 1 ? "s" : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-1 text-xs text-muted-foreground">
                      <CalendarClock className="h-3 w-3" />
                      {scenario.publish_delay_seconds}s
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Publish Jobs */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-primary" />
            Recent Publish Jobs
          </CardTitle>
          <CardDescription>Latest publish queue activity</CardDescription>
        </CardHeader>
        <CardContent>
          {recentJobs.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-sm text-muted-foreground">
              No publish jobs
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left">
                    <th className="pb-3 pr-4 font-medium text-muted-foreground">Status</th>
                    <th className="pb-3 pr-4 font-medium text-muted-foreground">Draft ID</th>
                    <th className="pb-3 pr-4 font-medium text-muted-foreground">Scheduled</th>
                    <th className="pb-3 pr-4 font-medium text-muted-foreground">Attempts</th>
                    <th className="pb-3 font-medium text-muted-foreground">Error</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {recentJobs.map((job) => (
                    <tr key={job.id} className="transition-colors hover:bg-muted/50">
                      <td className="py-3 pr-4">
                        <JobStatusBadge status={job.status} />
                      </td>
                      <td className="py-3 pr-4 font-mono text-xs">{job.draft_id}</td>
                      <td className="py-3 pr-4 text-muted-foreground">
                        {new Date(job.not_before).toLocaleString()}
                      </td>
                      <td className="py-3 pr-4">
                        <span
                          className={cn(
                            "text-xs font-medium",
                            job.attempt_count > 2
                              ? "text-red-600 dark:text-red-400"
                              : "text-muted-foreground"
                          )}
                        >
                          {job.attempt_count}
                        </span>
                      </td>
                      <td className="py-3">
                        {job.last_error ? (
                          <span className="text-xs text-red-600 dark:text-red-400 truncate max-w-[200px] block">
                            {job.last_error}
                          </span>
                        ) : (
                          <span className="text-xs text-muted-foreground">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

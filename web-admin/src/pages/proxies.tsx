import { useState, useCallback } from "react";
import { useApp } from "@/components/app-provider";
import { apiFetch } from "@/lib/api";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import {
  Plus,
  Activity,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Loader2,
  Globe,
} from "lucide-react";
import type { ProxyItem } from "@/types";

type ProxyForm = {
  type: "socks5" | "http";
  host: string;
  port: number;
  username: string;
  enabled: boolean;
};

const defaultForm: ProxyForm = {
  type: "socks5",
  host: "",
  port: 1080,
  username: "",
  enabled: true,
};

function EnabledBadge({ enabled }: { enabled: boolean }) {
  return enabled ? (
    <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 dark:text-emerald-400">
      <CheckCircle2 className="h-3.5 w-3.5" />
      Enabled
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground">
      <XCircle className="h-3.5 w-3.5" />
      Disabled
    </span>
  );
}

export function ProxiesPage() {
  const { data, loading, error, refresh } = useApp();
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState<ProxyForm>(defaultForm);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [bulkText, setBulkText] = useState("");
  const [bulkSubmitting, setBulkSubmitting] = useState(false);

  const updateForm = useCallback(
    <K extends keyof ProxyForm>(key: K, value: ProxyForm[K]) => {
      setForm((prev) => ({ ...prev, [key]: value }));
    },
    []
  );

  const resetForm = useCallback(() => {
    setFormOpen(false);
    setForm(defaultForm);
    setSubmitError(null);
  }, []);

  const handleBulkImport = useCallback(async () => {
    if (!bulkText.trim()) return;
    setBulkSubmitting(true);
    setSubmitError(null);
    try {
      await apiFetch<ProxyItem[]>("/proxies/bulk", {
        method: "POST",
        body: JSON.stringify({ lines: bulkText }),
      });
      setBulkText("");
      await refresh();
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Bulk import failed"
      );
    } finally {
      setBulkSubmitting(false);
    }
  }, [bulkText, refresh]);

  const handleSubmit = useCallback(async () => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      await apiFetch<ProxyItem>("/proxies", {
        method: "POST",
        body: JSON.stringify({
          type: form.type,
          host: form.host,
          port: form.port,
          username: form.username || null,
          enabled: form.enabled,
        }),
      });
      await refresh();
      resetForm();
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Failed to create proxy"
      );
    } finally {
      setSubmitting(false);
    }
  }, [form, refresh, resetForm]);

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex items-center gap-2 text-muted-foreground">
          <Activity className="h-5 w-5 animate-spin" />
          <span className="text-sm font-medium">Loading proxies...</span>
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
              <AlertTriangle className="h-5 w-5 text-red-600 dark:text-red-400" />
              <CardTitle className="text-red-600 dark:text-red-400">
                Error loading data
              </CardTitle>
            </div>
            <CardDescription>{error}</CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  const proxies = data?.proxies ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Proxies</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Manage SOCKS5 and HTTP proxies for account connections.
          </p>
        </div>
        <Button onClick={() => setFormOpen(true)}>
          <Plus className="mr-2 h-4 w-4" />
          Add Proxy
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Bulk import</CardTitle>
          <CardDescription>
            One <code className="text-xs">host:port</code> or{" "}
            <code className="text-xs">host:port:user:pass</code> per line (SOCKS5).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <Textarea
            value={bulkText}
            onChange={(e) => setBulkText(e.target.value)}
            rows={5}
            placeholder="proxy1.example.com:1080&#10;proxy2.example.com:1080:user:pass"
            className="font-mono text-sm"
          />
          <Button
            type="button"
            onClick={handleBulkImport}
            disabled={!bulkText.trim() || bulkSubmitting}
          >
            {bulkSubmitting && (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            )}
            Import lines
          </Button>
        </CardContent>
      </Card>

      {formOpen && (
        <Card className="border-primary/20">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Globe className="h-4 w-4 text-primary" />
              Add New Proxy
            </CardTitle>
            <CardDescription>
              Configure a new proxy for Telegram account connections.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {submitError && (
              <div className="mb-4 flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-400">
                <XCircle className="h-4 w-4 shrink-0" />
                {submitError}
              </div>
            )}
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="type">Type</Label>
                <Select
                  value={form.type}
                  onValueChange={(v) =>
                    updateForm("type", v as "socks5" | "http")
                  }
                >
                  <SelectTrigger id="type">
                    <SelectValue placeholder="Select type" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="socks5">SOCKS5</SelectItem>
                    <SelectItem value="http">HTTP</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="host">Host</Label>
                <Input
                  id="host"
                  placeholder="127.0.0.1"
                  value={form.host}
                  onChange={(e) => updateForm("host", e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="port">Port</Label>
                <Input
                  id="port"
                  type="number"
                  placeholder="1080"
                  value={form.port}
                  onChange={(e) =>
                    updateForm("port", parseInt(e.target.value, 10) || 0)
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="username">Username (optional)</Label>
                <Input
                  id="username"
                  placeholder="proxy_user"
                  value={form.username}
                  onChange={(e) => updateForm("username", e.target.value)}
                />
              </div>
            </div>
            <div className="mt-4 flex items-center gap-2">
              <input
                id="enabled"
                type="checkbox"
                checked={form.enabled}
                onChange={(e) => updateForm("enabled", e.target.checked)}
                className="h-4 w-4 rounded border-border text-primary focus:ring-ring"
              />
              <Label htmlFor="enabled" className="font-normal">
                Enabled
              </Label>
            </div>
            <div className="mt-6 flex items-center gap-2">
              <Button
                variant="outline"
                onClick={resetForm}
                disabled={submitting}
              >
                Cancel
              </Button>
              <Button
                onClick={handleSubmit}
                disabled={!form.host || !form.port || submitting}
              >
                {submitting && (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                )}
                Create Proxy
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Proxies</CardTitle>
          <CardDescription>
            {proxies.length} proxy{proxies.length !== 1 ? "ies" : "y"}{" "}
            configured
          </CardDescription>
        </CardHeader>
        <CardContent>
          {proxies.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-sm text-muted-foreground">
              No proxies configured yet.
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>ID</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Host</TableHead>
                  <TableHead>Port</TableHead>
                  <TableHead>Username</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {proxies.map((proxy) => (
                  <TableRow key={proxy.id}>
                    <TableCell className="font-medium font-mono text-xs">
                      {proxy.id}
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline" className="uppercase text-xs">
                        {proxy.type}
                      </Badge>
                    </TableCell>
                    <TableCell>{proxy.host}</TableCell>
                    <TableCell>{proxy.port}</TableCell>
                    <TableCell>
                      {proxy.username ?? (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </TableCell>
                    <TableCell>
                      <EnabledBadge enabled={proxy.enabled} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

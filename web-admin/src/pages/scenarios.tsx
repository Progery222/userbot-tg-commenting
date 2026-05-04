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
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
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
  Loader2,
  Activity,
  AlertTriangle,
  CheckCircle2,
  XCircle,
} from "lucide-react";
import type { Scenario } from "@/types";

type FormState = {
  name: string;
  prompt_template: string;
  reaction_count: number;
  publish_delay_seconds: number;
  allow_reassignment_on_block: boolean;
  channel_ids: string;
  account_ids: string[];
};

const defaultForm: FormState = {
  name: "",
  prompt_template: "You are a helpful assistant. Write a short, natural comment.",
  reaction_count: 1,
  publish_delay_seconds: 0,
  allow_reassignment_on_block: false,
  channel_ids: "",
  account_ids: [],
};

export function ScenariosPage() {
  const { data, loading, error, refresh } = useApp();
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState<FormState>(defaultForm);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitSuccess, setSubmitSuccess] = useState(false);

  const updateForm = useCallback(
    <K extends keyof FormState>(key: K, value: FormState[K]) => {
      setForm((prev) => ({ ...prev, [key]: value }));
    },
    []
  );

  const toggleAccount = useCallback((accountId: string) => {
    setForm((prev) => {
      const has = prev.account_ids.includes(accountId);
      return {
        ...prev,
        account_ids: has
          ? prev.account_ids.filter((id) => id !== accountId)
          : [...prev.account_ids, accountId],
      };
    });
  }, []);

  const resetForm = useCallback(() => {
    setForm(defaultForm);
    setSubmitError(null);
    setSubmitSuccess(false);
  }, []);

  const handleSubmit = useCallback(async () => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const channel_ids = form.channel_ids
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean);
      await apiFetch<Scenario>("/scenarios", {
        method: "POST",
        body: JSON.stringify({
          name: form.name,
          prompt_template: form.prompt_template,
          reaction_count: form.reaction_count,
          publish_delay_seconds: form.publish_delay_seconds,
          allow_reassignment_on_block: form.allow_reassignment_on_block,
          channel_ids,
          account_ids: form.account_ids,
        }),
      });
      setSubmitSuccess(true);
      await refresh();
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Failed to create scenario"
      );
    } finally {
      setSubmitting(false);
    }
  }, [form, refresh]);

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex items-center gap-2 text-muted-foreground">
          <Activity className="h-5 w-5 animate-spin" />
          <span className="text-sm font-medium">Loading scenarios...</span>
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

  const scenarios = data?.scenarios ?? [];
  const accounts = data?.accounts ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Scenarios</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Manage automation scenarios, channels, and linked accounts.
          </p>
        </div>
        <Button onClick={() => setFormOpen(true)}>
          <Plus className="mr-2 h-4 w-4" />
          Create Scenario
        </Button>
      </div>

      {formOpen && (
        <Card className="border-primary/20">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Plus className="h-4 w-4 text-primary" />
              Create New Scenario
            </CardTitle>
            <CardDescription>
              Configure a new scenario with target channels and assigned
              accounts.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {submitError && (
              <div className="mb-4 flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-400">
                <XCircle className="h-4 w-4 shrink-0" />
                {submitError}
              </div>
            )}

            {submitSuccess ? (
              <div className="flex flex-col items-center justify-center py-8">
                <CheckCircle2 className="h-12 w-12 text-emerald-600 dark:text-emerald-400" />
                <p className="mt-4 text-lg font-semibold">
                  Scenario created successfully
                </p>
                <p className="text-sm text-muted-foreground">
                  The scenario has been added and is ready to use.
                </p>
                <Button
                  className="mt-6"
                  onClick={() => {
                    setFormOpen(false);
                    resetForm();
                  }}
                >
                  Done
                </Button>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="name">Name</Label>
                  <Input
                    id="name"
                    placeholder="My Scenario"
                    value={form.name}
                    onChange={(e) => updateForm("name", e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="prompt_template">LLM prompt (system)</Label>
                  <Textarea
                    id="prompt_template"
                    rows={4}
                    value={form.prompt_template}
                    onChange={(e) =>
                      updateForm("prompt_template", e.target.value)
                    }
                  />
                </div>
                <div className="flex items-center gap-2">
                  <input
                    id="allow_reassignment"
                    type="checkbox"
                    checked={form.allow_reassignment_on_block}
                    onChange={(e) =>
                      updateForm(
                        "allow_reassignment_on_block",
                        e.target.checked
                      )
                    }
                    className="h-4 w-4 rounded border-border"
                  />
                  <Label htmlFor="allow_reassignment" className="font-normal">
                    Reassign publish to another scenario account on long flood
                    wait
                  </Label>
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="reaction_count">Reaction Count</Label>
                    <Input
                      id="reaction_count"
                      type="number"
                      min={0}
                      value={form.reaction_count}
                      onChange={(e) =>
                        updateForm(
                          "reaction_count",
                          Number(e.target.value)
                        )
                      }
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="publish_delay_seconds">
                      Publish Delay (seconds)
                    </Label>
                    <Input
                      id="publish_delay_seconds"
                      type="number"
                      min={0}
                      value={form.publish_delay_seconds}
                      onChange={(e) =>
                        updateForm(
                          "publish_delay_seconds",
                          Number(e.target.value)
                        )
                      }
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="channel_ids">Channel IDs</Label>
                  <Textarea
                    id="channel_ids"
                    placeholder="Enter one channel ID per line"
                    value={form.channel_ids}
                    onChange={(e) =>
                      updateForm("channel_ids", e.target.value)
                    }
                    rows={4}
                  />
                  <p className="text-xs text-muted-foreground">
                    One Telegram channel ID per line.
                  </p>
                </div>
                <div className="space-y-2">
                  <Label>Accounts</Label>
                  <div className="rounded-md border p-3 space-y-2">
                    {accounts.length === 0 ? (
                      <p className="text-sm text-muted-foreground">
                        No accounts available.
                      </p>
                    ) : (
                      accounts.map((account) => (
                        <div
                          key={account.id}
                          className="flex items-center gap-2"
                        >
                          <input
                            id={`account-${account.id}`}
                            type="checkbox"
                            checked={form.account_ids.includes(account.id)}
                            onChange={() => toggleAccount(account.id)}
                            className="h-4 w-4 rounded border-border text-primary focus:ring-ring"
                          />
                          <Label
                            htmlFor={`account-${account.id}`}
                            className="font-normal"
                          >
                            {account.label} ({account.phone_number})
                          </Label>
                        </div>
                      ))
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-2 pt-2">
                  <Button
                    onClick={handleSubmit}
                    disabled={
                      !form.name ||
                      form.account_ids.length === 0 ||
                      submitting
                    }
                  >
                    {submitting && (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    )}
                    Create
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => {
                      setFormOpen(false);
                      resetForm();
                    }}
                    disabled={submitting}
                  >
                    Cancel
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Scenarios</CardTitle>
          <CardDescription>
            {scenarios.length} scenario{scenarios.length !== 1 ? "s" : ""}{" "}
            configured
          </CardDescription>
        </CardHeader>
        <CardContent>
          {scenarios.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-sm text-muted-foreground">
              No scenarios configured yet.
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead>Reactions</TableHead>
                  <TableHead>Delay (s)</TableHead>
                  <TableHead>Channels</TableHead>
                  <TableHead>Accounts</TableHead>
                  <TableHead>Flood reassign</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {scenarios.map((scenario) => (
                  <TableRow key={scenario.id}>
                    <TableCell className="font-medium">
                      {scenario.name}
                    </TableCell>
                    <TableCell>{scenario.reaction_count}</TableCell>
                    <TableCell>{scenario.publish_delay_seconds}</TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-1">
                        {scenario.channel_ids.map((cid) => (
                          <Badge key={cid} variant="outline">
                            {cid}
                          </Badge>
                        ))}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-1">
                        {scenario.account_ids.map((aid) => {
                          const acc = accounts.find((a) => a.id === aid);
                          return (
                            <Badge key={aid} variant="secondary">
                              {acc?.label ?? aid}
                            </Badge>
                          );
                        })}
                      </div>
                    </TableCell>
                    <TableCell>
                      {scenario.allow_reassignment_on_block ? "Yes" : "No"}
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

import { useState, useCallback, useMemo } from "react";
import { useApp } from "@/components/app-provider";
import { useT } from "@/lib/i18n";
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Plus, Loader2, AlertTriangle, Globe, CheckCircle2, XCircle } from "lucide-react";
import type { Target } from "@/types";

interface FormState {
  title: string;
  telegram_channel_id: string;
  username: string;
  discussion_chat_id: string;
  discussion_title: string;
  account_id: string;
  auto_join: boolean;
}

const defaultForm: FormState = {
  title: "",
  telegram_channel_id: "",
  username: "",
  discussion_chat_id: "",
  discussion_title: "",
  account_id: "",
  auto_join: true,
};

export function TargetsPage() {
  const { data, loading, error, refresh } = useApp();
  const t = useT();
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState<FormState>(defaultForm);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitSuccess, setSubmitSuccess] = useState(false);
  const [resolveAccountId, setResolveAccountId] = useState("");
  const [resolveBusyId, setResolveBusyId] = useState<string | null>(null);
  const [resolveMessage, setResolveMessage] = useState<string | null>(null);

  const update = useCallback(
    <K extends keyof FormState>(key: K, value: FormState[K]) =>
      setForm((p) => ({ ...p, [key]: value })),
    []
  );

  const reset = useCallback(() => {
    setForm(defaultForm);
    setSubmitError(null);
    setSubmitSuccess(false);
  }, []);

  const handleSubmit = useCallback(async () => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const payload: Record<string, unknown> = {
        title: form.title,
        telegram_channel_id: form.telegram_channel_id.trim(),
      };
      if (form.username.trim()) payload.username = form.username.trim();
      if (form.discussion_chat_id.trim())
        payload.discussion_chat_id = form.discussion_chat_id.trim();
      if (form.discussion_title.trim())
        payload.discussion_title = form.discussion_title.trim();

      await apiFetch<Target>("/targets", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (form.auto_join && form.account_id && (form.username.trim() || form.telegram_channel_id.trim())) {
        const joinTarget = form.username.trim() || form.telegram_channel_id.trim();
        try {
          await apiFetch(`/accounts/${form.account_id}/join`, {
            method: "POST",
            body: JSON.stringify({ target: joinTarget, join_type: "public" }),
          });
        } catch (e) {
          // не валим создание target из-за ошибки подписки
          console.warn("auto-join failed:", e);
        }
      }

      setSubmitSuccess(true);
      await refresh();
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : t("targets.failed"));
    } finally {
      setSubmitting(false);
    }
  }, [form, refresh, t]);

  const targets = data?.targets ?? [];
  const accounts = data?.accounts ?? [];
  const sessionsByAccount = useMemo(() => {
    const m = new Map<string, { auth_step: string }>();
    data?.sessions?.forEach((s) => m.set(s.account_id, s));
    return m;
  }, [data?.sessions]);

  const resolveReadyAccounts = useMemo(
    () =>
      accounts.filter((a) => {
        if (a.status !== "connected") return false;
        return sessionsByAccount.get(a.id)?.auth_step === "authorized";
      }),
    [accounts, sessionsByAccount]
  );

  const runResolveDiscussion = useCallback(
    async (targetId: string) => {
      setResolveMessage(null);
      if (!resolveAccountId) {
        setResolveMessage(t("targets.resolveNeedAccount"));
        return;
      }
      setResolveBusyId(targetId);
      try {
        await apiFetch(`/targets/${targetId}/validate`, {
          method: "POST",
          body: JSON.stringify({ account_id: resolveAccountId }),
        });
        setResolveMessage("OK — discussion сохранён, статус valid.");
        await refresh();
      } catch (e) {
        setResolveMessage(
          e instanceof Error ? e.message : t("targets.failed")
        );
      } finally {
        setResolveBusyId(null);
      }
    },
    [resolveAccountId, refresh, t]
  );

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex items-center gap-2 text-muted-foreground">
          <Loader2 className="h-5 w-5 animate-spin" />
          <span className="text-sm font-medium">{t("targets.loadingMsg")}</span>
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
              <CardTitle className="text-red-600 dark:text-red-400">{t("common.error")}</CardTitle>
            </div>
            <CardDescription>{error}</CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t("targets.title")}</h1>
          <p className="text-sm text-muted-foreground mt-1">{t("targets.subtitle")}</p>
        </div>
        <Button onClick={() => setFormOpen(true)}>
          <Plus className="mr-2 h-4 w-4" />
          {t("targets.createButton")}
        </Button>
      </div>

      {formOpen && (
        <Card className="border-primary/20">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Plus className="h-4 w-4 text-primary" />
              {t("targets.createTitle")}
            </CardTitle>
            <CardDescription>{t("targets.createDesc")}</CardDescription>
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
                <p className="mt-4 text-lg font-semibold">{t("targets.successTitle")}</p>
                <p className="text-sm text-muted-foreground">{t("targets.successDesc")}</p>
                <Button
                  className="mt-6"
                  onClick={() => {
                    setFormOpen(false);
                    reset();
                  }}
                >
                  {t("common.done")}
                </Button>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="title">{t("targets.titleField")}</Label>
                  <Input
                    id="title"
                    placeholder={t("targets.titlePlaceholder")}
                    value={form.title}
                    onChange={(e) => update("title", e.target.value)}
                  />
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="telegram_channel_id">{t("targets.channelId")}</Label>
                    <Input
                      id="telegram_channel_id"
                      placeholder="-1001234567890"
                      value={form.telegram_channel_id}
                      onChange={(e) => update("telegram_channel_id", e.target.value)}
                    />
                    <p className="text-xs text-muted-foreground">{t("targets.channelIdHint")}</p>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="username">{t("targets.username")}</Label>
                    <Input
                      id="username"
                      placeholder="@my_channel"
                      value={form.username}
                      onChange={(e) => update("username", e.target.value)}
                    />
                    <p className="text-xs text-muted-foreground">{t("targets.usernameHint")}</p>
                  </div>
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="discussion_chat_id">{t("targets.discussionId")}</Label>
                    <Input
                      id="discussion_chat_id"
                      placeholder="-1009876543210"
                      value={form.discussion_chat_id}
                      onChange={(e) => update("discussion_chat_id", e.target.value)}
                    />
                    <p className="text-xs text-muted-foreground">{t("targets.discussionIdHint")}</p>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="discussion_title">{t("targets.discussionTitle")}</Label>
                    <Input
                      id="discussion_title"
                      placeholder={t("targets.discussionTitlePlaceholder")}
                      value={form.discussion_title}
                      onChange={(e) => update("discussion_title", e.target.value)}
                    />
                  </div>
                </div>

                <div className="rounded-md border p-3 space-y-3">
                  <div className="flex items-center gap-2">
                    <input
                      id="auto_join"
                      type="checkbox"
                      checked={form.auto_join}
                      onChange={(e) => update("auto_join", e.target.checked)}
                      className="h-4 w-4 rounded border-border"
                    />
                    <Label htmlFor="auto_join" className="font-normal">
                      {t("targets.autoJoin")}
                    </Label>
                  </div>
                  {form.auto_join && (
                    <div className="space-y-2">
                      <Label htmlFor="account_id">{t("targets.joinAccount")}</Label>
                      <select
                        id="account_id"
                        value={form.account_id}
                        onChange={(e) => update("account_id", e.target.value)}
                        className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                      >
                        <option value="">{t("targets.joinAccountPlaceholder")}</option>
                        {accounts.map((a) => (
                          <option key={a.id} value={a.id}>
                            {a.label} ({a.phone_number})
                          </option>
                        ))}
                      </select>
                      <p className="text-xs text-muted-foreground">{t("targets.autoJoinHint")}</p>
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-2 pt-2">
                  <Button
                    onClick={handleSubmit}
                    disabled={!form.title || !form.telegram_channel_id || submitting}
                  >
                    {submitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                    {t("common.create")}
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => {
                      setFormOpen(false);
                      reset();
                    }}
                    disabled={submitting}
                  >
                    {t("common.cancel")}
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Globe className="h-4 w-4 text-primary" />
            {t("targets.listTitle")}
          </CardTitle>
          <CardDescription>
            {targets.length} {t("targets.configured")}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-md border border-border bg-muted/30 p-4 space-y-2">
            <Label htmlFor="resolve_account">{t("targets.resolveAccount")}</Label>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <select
                id="resolve_account"
                value={resolveAccountId}
                onChange={(e) => setResolveAccountId(e.target.value)}
                className="w-full max-w-md rounded-md border border-input bg-background px-3 py-2 text-sm sm:flex-1"
              >
                <option value="">—</option>
                {resolveReadyAccounts.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.label} ({a.phone_number})
                  </option>
                ))}
              </select>
            </div>
            <p className="text-xs text-muted-foreground">
              {t("targets.resolveDiscussionHint")}
            </p>
            {resolveMessage && (
              <p className="text-sm text-muted-foreground whitespace-pre-wrap break-all">
                {resolveMessage}
              </p>
            )}
          </div>
          {targets.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-sm text-muted-foreground">
              {t("targets.empty")}
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("targets.colTitle")}</TableHead>
                  <TableHead>{t("targets.colChannelId")}</TableHead>
                  <TableHead>{t("targets.colUsername")}</TableHead>
                  <TableHead>{t("targets.colStatus")}</TableHead>
                  <TableHead className="text-right">{t("targets.colActions")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {targets.map((tg) => {
                  const isChannel =
                    !tg.target_type || tg.target_type === "channel";
                  return (
                    <TableRow key={tg.id}>
                      <TableCell className="font-medium">{tg.title}</TableCell>
                      <TableCell className="font-mono text-xs">
                        {tg.telegram_channel_id}
                      </TableCell>
                      <TableCell>
                        {tg.username ? `@${tg.username}` : "—"}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={
                            tg.validation_status === "valid"
                              ? "default"
                              : "outline"
                          }
                        >
                          {tg.validation_status}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        {isChannel ? (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            disabled={
                              resolveBusyId === tg.id ||
                              resolveReadyAccounts.length === 0
                            }
                            onClick={() => void runResolveDiscussion(tg.id)}
                          >
                            {resolveBusyId === tg.id ? (
                              <>
                                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                                {t("targets.resolveRunning")}
                              </>
                            ) : (
                              t("targets.resolveDiscussion")
                            )}
                          </Button>
                        ) : (
                          "—"
                        )}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

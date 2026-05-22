import { useState, useCallback } from "react";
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
  Pencil,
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
  approval_required: boolean;
  is_active: boolean;
  target_ids: string[];
  account_ids: string[];
  account_tags: string[];
};

const defaultForm: FormState = {
  name: "",
  prompt_template: "You are a helpful assistant. Write a short, natural comment.",
  reaction_count: 1,
  publish_delay_seconds: 0,
  allow_reassignment_on_block: false,
  approval_required: false,
  is_active: true,
  target_ids: [],
  account_ids: [],
  account_tags: [],
};

export function ScenariosPage() {
  const { data, loading, error, refresh } = useApp();
  const t = useT();
  const [formOpen, setFormOpen] = useState(false);
  const [editingScenarioId, setEditingScenarioId] = useState<string | null>(
    null
  );
  const [form, setForm] = useState<FormState>(defaultForm);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitSuccess, setSubmitSuccess] = useState(false);

  // Quick-add: один ID discussion-группы → бэкенд создаёт TargetChannel и
  // ставит join-jobs для выбранных аккаунтов автоматически.
  const [quickGroupId, setQuickGroupId] = useState("");
  const [quickInvite, setQuickInvite] = useState("");
  const [quickAdding, setQuickAdding] = useState(false);
  const [quickError, setQuickError] = useState<string | null>(null);
  const [quickInfo, setQuickInfo] = useState<string | null>(null);
  /** Обычная супергруппа / тест: реагировать на все сообщения (не только «пост канала»). */
  const [quickPlainGroup, setQuickPlainGroup] = useState(true);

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

  const toggleTarget = useCallback((targetId: string) => {
    setForm((prev) => {
      const has = prev.target_ids.includes(targetId);
      return {
        ...prev,
        target_ids: has
          ? prev.target_ids.filter((id) => id !== targetId)
          : [...prev.target_ids, targetId],
      };
    });
  }, []);

  const resetForm = useCallback(() => {
    setForm(defaultForm);
    setSubmitError(null);
    setSubmitSuccess(false);
    setEditingScenarioId(null);
  }, []);

  const openEditScenario = useCallback((s: Scenario) => {
    setSubmitError(null);
    setSubmitSuccess(false);
    setEditingScenarioId(s.id);
    setForm({
      name: s.name,
      prompt_template: s.prompt_template ?? "",
      reaction_count: s.reaction_count,
      publish_delay_seconds: s.publish_delay_seconds,
      allow_reassignment_on_block: s.allow_reassignment_on_block,
      approval_required: s.approval_required ?? true,
      is_active: s.is_active ?? true,
      target_ids: [...s.channel_ids],
      account_ids: [...s.account_ids],
      account_tags: [...(s.account_tags ?? [])],
    });
    setFormOpen(true);
  }, []);

  const handleQuickAddDiscussion = useCallback(async () => {
    if (!quickGroupId.trim()) {
      setQuickError("Введите ID или @username группы");
      return;
    }
    setQuickAdding(true);
    setQuickError(null);
    setQuickInfo(null);
    try {
      const resp = await apiFetch<{
        target_id: string;
        joins_queued: number;
        scenario_updated: boolean;
        telegram_chat_id: string;
      }>("/targets/quick-add-discussion", {
        method: "POST",
        body: JSON.stringify({
          group_id: quickGroupId.trim(),
          invite_link: quickInvite.trim() || null,
          account_ids: form.account_ids,
          plain_group: quickPlainGroup,
        }),
      });
      setQuickInfo(
        `Группа ${resp.telegram_chat_id} добавлена. Поставлено join-jobs: ${resp.joins_queued}.`
      );
      // Автоматически отметим её в списке целей сценария.
      setForm((prev) =>
        prev.target_ids.includes(resp.target_id)
          ? prev
          : { ...prev, target_ids: [...prev.target_ids, resp.target_id] }
      );
      setQuickGroupId("");
      setQuickInvite("");
      await refresh();
    } catch (err) {
      setQuickError(err instanceof Error ? err.message : "Не удалось добавить");
    } finally {
      setQuickAdding(false);
    }
  }, [quickGroupId, quickInvite, quickPlainGroup, form.account_ids, refresh]);

  const handleSubmit = useCallback(async () => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const body = {
        name: form.name,
        prompt_template: form.prompt_template,
        reaction_count: form.reaction_count,
        publish_delay_seconds: form.publish_delay_seconds,
        allow_reassignment_on_block: form.allow_reassignment_on_block,
        approval_required: form.approval_required,
        channel_ids: form.target_ids,
        account_ids: form.account_ids,
        account_tags: form.account_tags,
        ...(editingScenarioId ? { is_active: form.is_active } : {}),
      };
      if (editingScenarioId) {
        await apiFetch<Scenario>(`/scenarios/${editingScenarioId}`, {
          method: "PATCH",
          body: JSON.stringify(body),
        });
      } else {
        await apiFetch<Scenario>("/scenarios", {
          method: "POST",
          body: JSON.stringify(body),
        });
      }
      setSubmitSuccess(true);
      await refresh();
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : editingScenarioId
            ? t("scenarios.saveFailed")
            : t("scenarios.failed")
      );
    } finally {
      setSubmitting(false);
    }
  }, [form, editingScenarioId, refresh, t]);

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex items-center gap-2 text-muted-foreground">
          <Activity className="h-5 w-5 animate-spin" />
          <span className="text-sm font-medium">{t("scenarios.loadingMsg")}</span>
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
                {t("common.error")}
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
  const targets = data?.targets ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t("scenarios.title")}</h1>
          <p className="text-sm text-muted-foreground mt-1">
            {t("scenarios.subtitle")}
          </p>
        </div>
        <Button
          onClick={() => {
            resetForm();
            setFormOpen(true);
          }}
        >
          <Plus className="mr-2 h-4 w-4" />
          {t("scenarios.createButton")}
        </Button>
      </div>

      {formOpen && (
        <Card className="border-primary/20">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              {editingScenarioId ? (
                <Pencil className="h-4 w-4 text-primary" />
              ) : (
                <Plus className="h-4 w-4 text-primary" />
              )}
              {editingScenarioId ? t("scenarios.editTitle") : t("scenarios.createTitle")}
            </CardTitle>
            <CardDescription>
              {editingScenarioId ? t("scenarios.editDesc") : t("scenarios.createDesc")}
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
                  {editingScenarioId
                    ? t("scenarios.successUpdated")
                    : t("scenarios.successTitle")}
                </p>
                <p className="text-sm text-muted-foreground">
                  {editingScenarioId
                    ? t("scenarios.successDescUpdated")
                    : t("scenarios.successDesc")}
                </p>
                <Button
                  className="mt-6"
                  onClick={() => {
                    setFormOpen(false);
                    resetForm();
                  }}
                >
                  {t("common.done")}
                </Button>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="name">{t("scenarios.name")}</Label>
                  <Input
                    id="name"
                    placeholder={t("scenarios.namePlaceholder")}
                    value={form.name}
                    onChange={(e) => updateForm("name", e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="prompt_template">{t("scenarios.prompt")}</Label>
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
                    {t("scenarios.reassign")}
                  </Label>
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="reaction_count">{t("scenarios.reactionCount")}</Label>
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
                      {t("scenarios.publishDelay")}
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
                {!editingScenarioId && (
                  <div className="space-y-2 rounded-md border border-dashed p-3">
                    <Label>Быстро добавить группу обсуждений</Label>
                    <p className="text-xs text-muted-foreground">
                      Введите ID (например, -1001234567890), @username или
                      https://t.me/... Бэкенд создаст цель и автоматически
                      поставит join-jobs для выбранных аккаунтов.
                    </p>
                    <div className="flex items-center gap-2">
                      <input
                        id="quick_plain_group"
                        type="checkbox"
                        checked={quickPlainGroup}
                        onChange={(e) => setQuickPlainGroup(e.target.checked)}
                        className="h-4 w-4 rounded border-border"
                        disabled={quickAdding}
                      />
                      <Label htmlFor="quick_plain_group" className="font-normal text-sm">
                        {t("scenarios.quickPlainGroup")}
                      </Label>
                    </div>
                    <p className="text-xs text-muted-foreground -mt-1 pl-6">
                      {t("scenarios.quickPlainGroupHint")}
                    </p>
                    <div className="flex flex-col gap-2 md:flex-row">
                      <Input
                        placeholder="-100… или @group или https://t.me/+hash"
                        value={quickGroupId}
                        onChange={(e) => setQuickGroupId(e.target.value)}
                        disabled={quickAdding}
                      />
                      <Input
                        placeholder="invite-link (для приватных)"
                        value={quickInvite}
                        onChange={(e) => setQuickInvite(e.target.value)}
                        disabled={quickAdding}
                      />
                      <Button
                        type="button"
                        variant="outline"
                        onClick={handleQuickAddDiscussion}
                        disabled={quickAdding || !quickGroupId.trim()}
                      >
                        {quickAdding && (
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        )}
                        Добавить
                      </Button>
                    </div>
                    {quickError && (
                      <p className="text-xs text-red-600">{quickError}</p>
                    )}
                    {quickInfo && (
                      <p className="text-xs text-emerald-600">{quickInfo}</p>
                    )}
                  </div>
                )}
                <div className="space-y-2">
                  <Label>{t("scenarios.channelIds")}</Label>
                  <div className="rounded-md border p-3 space-y-2 max-h-48 overflow-auto">
                    {targets.length === 0 ? (
                      <p className="text-sm text-muted-foreground">
                        {t("scenarios.noTargets")}
                      </p>
                    ) : (
                      targets.map((tg) => (
                        <div key={tg.id} className="flex items-center gap-2">
                          <input
                            id={`target-${tg.id}`}
                            type="checkbox"
                            checked={form.target_ids.includes(tg.id)}
                            onChange={() => toggleTarget(tg.id)}
                            className="h-4 w-4 rounded border-border"
                          />
                          <Label htmlFor={`target-${tg.id}`} className="font-normal flex-1">
                            <span className="font-medium">{tg.title}</span>
                            <span className="text-xs text-muted-foreground ml-2 font-mono">
                              {tg.username ? `@${tg.username}` : tg.telegram_channel_id}
                            </span>
                          </Label>
                        </div>
                      ))
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <input
                    id="approval_required"
                    type="checkbox"
                    checked={form.approval_required}
                    onChange={(e) => updateForm("approval_required", e.target.checked)}
                    className="h-4 w-4 rounded border-border"
                  />
                  <Label htmlFor="approval_required" className="font-normal">
                    {t("scenarios.approvalRequired")}
                  </Label>
                </div>
                {editingScenarioId && (
                  <div className="flex items-center gap-2">
                    <input
                      id="is_active"
                      type="checkbox"
                      checked={form.is_active}
                      onChange={(e) => updateForm("is_active", e.target.checked)}
                      className="h-4 w-4 rounded border-border"
                    />
                    <Label htmlFor="is_active" className="font-normal">
                      {t("scenarios.scenarioActive")}
                    </Label>
                  </div>
                )}
                <div className="space-y-2">
                  <Label>{t("scenarios.accounts")}</Label>
                  <div className="rounded-md border p-3 space-y-2">
                    {accounts.length === 0 ? (
                      <p className="text-sm text-muted-foreground">
                        {t("scenarios.noAccounts")}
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
                      form.target_ids.length === 0 ||
                      submitting
                    }
                  >
                    {submitting && (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    )}
                    {editingScenarioId
                      ? t("scenarios.saveChanges")
                      : t("common.create")}
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => {
                      setFormOpen(false);
                      resetForm();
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
          <CardTitle>{t("scenarios.listTitle")}</CardTitle>
          <CardDescription>
            {scenarios.length} {t("scenarios.configured")}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {scenarios.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-sm text-muted-foreground">
              {t("scenarios.empty")}
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("scenarios.name")}</TableHead>
                  <TableHead>{t("scenarios.colReactions")}</TableHead>
                  <TableHead>{t("scenarios.colDelay")}</TableHead>
                  <TableHead>{t("scenarios.colChannels")}</TableHead>
                  <TableHead>{t("scenarios.accounts")}</TableHead>
                  <TableHead>{t("scenarios.colFloodReassign")}</TableHead>
                  <TableHead className="w-[100px] text-right">
                    {t("scenarios.colActions")}
                  </TableHead>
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
                      {scenario.allow_reassignment_on_block
                        ? t("common.yes")
                        : t("common.no")}
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="h-8 gap-1"
                        onClick={() => openEditScenario(scenario)}
                      >
                        <Pencil className="h-3.5 w-3.5" />
                        {t("scenarios.edit")}
                      </Button>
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

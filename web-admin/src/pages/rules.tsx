import { useCallback, useEffect, useState } from "react";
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Plus, Trash2, GitBranch } from "lucide-react";

type Rule = {
  id: string;
  name: string;
  description: string | null;
  is_active: boolean;
  priority: number;
  trigger: Record<string, unknown>;
  conditions: Record<string, unknown>[];
  actions: Record<string, unknown>[];
  account_tags: string[];
  created_at: string;
  updated_at: string;
};

const TRIGGER_OPTIONS = [
  "OnNewPost",
  "OnNewPrivateMessage",
  "OnMention",
] as const;

const STARTER_CONDITIONS = `[
  {"type":"regex","field":"text","pattern":"крипто|бtcoin"}
]`;

const STARTER_ACTIONS = `[
  {"type":"Log","message":"crypto post matched"}
]`;

export function RulesPage() {
  const { adminToken } = useApp();
  const [rules, setRules] = useState<Rule[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [trigger, setTrigger] = useState<string>("OnNewPost");
  const [priority, setPriority] = useState(100);
  const [isActive, setIsActive] = useState(true);
  const [accountTags, setAccountTags] = useState("");
  const [conditionsText, setConditionsText] = useState(STARTER_CONDITIONS);
  const [actionsText, setActionsText] = useState(STARTER_ACTIONS);

  const reload = useCallback(async () => {
    if (!adminToken) return;
    setLoading(true);
    try {
      const data = await apiFetch<Rule[]>("/rules");
      setRules(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [adminToken]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const submit = useCallback(async () => {
    setError(null);
    let conditions: Record<string, unknown>[];
    let actions: Record<string, unknown>[];
    try {
      conditions = JSON.parse(conditionsText);
      actions = JSON.parse(actionsText);
      if (!Array.isArray(conditions) || !Array.isArray(actions)) {
        throw new Error("conditions/actions должны быть массивами");
      }
    } catch (e) {
      setError(`Invalid JSON: ${e instanceof Error ? e.message : String(e)}`);
      return;
    }
    try {
      await apiFetch<Rule>("/rules", {
        method: "POST",
        body: JSON.stringify({
          name,
          description: description || null,
          is_active: isActive,
          priority,
          trigger: { type: trigger },
          conditions,
          actions,
          account_tags: accountTags
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
        }),
      });
      setName("");
      setDescription("");
      setAccountTags("");
      void reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [
    accountTags,
    actionsText,
    conditionsText,
    description,
    isActive,
    name,
    priority,
    reload,
    trigger,
  ]);

  const remove = useCallback(
    async (id: string) => {
      if (!confirm("Удалить правило?")) return;
      try {
        await apiFetch(`/rules/${id}`, { method: "DELETE" });
        void reload();
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    },
    [reload],
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <GitBranch className="h-6 w-6" /> Logic Builder
        </h1>
        <p className="text-sm text-muted-foreground mt-1">
          Trigger → Conditions → Actions. Правила выполняются в обработчиках событий по приоритету.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Создать правило</CardTitle>
          <CardDescription>
            Поддерживаемые типы условий: <code>regex</code>, <code>time_window</code>,{" "}
            <code>account_status</code>. Действия: <code>Log</code>, <code>Ignore</code>.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <Label>Имя</Label>
              <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="crypto-spam" />
            </div>
            <div>
              <Label>Описание</Label>
              <Input
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="(опционально)"
              />
            </div>
            <div>
              <Label>Trigger</Label>
              <select
                value={trigger}
                onChange={(e) => setTrigger(e.target.value)}
                className="block w-full rounded border bg-background p-2 text-sm"
              >
                {TRIGGER_OPTIONS.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <Label>Priority</Label>
              <Input
                type="number"
                value={priority}
                onChange={(e) => setPriority(Number(e.target.value))}
              />
            </div>
            <div>
              <Label>Account tags (через запятую)</Label>
              <Input
                value={accountTags}
                onChange={(e) => setAccountTags(e.target.value)}
                placeholder="pm-bot, vip"
              />
            </div>
            <div className="flex items-end gap-2">
              <input
                id="is_active"
                type="checkbox"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
              />
              <Label htmlFor="is_active">is_active</Label>
            </div>
          </div>
          <div>
            <Label>Conditions (JSON-массив)</Label>
            <textarea
              value={conditionsText}
              onChange={(e) => setConditionsText(e.target.value)}
              rows={4}
              className="w-full rounded border bg-background p-2 font-mono text-xs"
            />
          </div>
          <div>
            <Label>Actions (JSON-массив)</Label>
            <textarea
              value={actionsText}
              onChange={(e) => setActionsText(e.target.value)}
              rows={4}
              className="w-full rounded border bg-background p-2 font-mono text-xs"
            />
          </div>
          {error ? <div className="text-sm text-destructive">{error}</div> : null}
          <Button onClick={submit} disabled={!name}>
            <Plus className="mr-2 h-4 w-4" /> Создать
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Активные правила</CardTitle>
          <CardDescription>{loading ? "Загружаю…" : `${rules.length} шт.`}</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Имя</TableHead>
                <TableHead>Trigger</TableHead>
                <TableHead>Prio</TableHead>
                <TableHead>Conds</TableHead>
                <TableHead>Acts</TableHead>
                <TableHead>Tags</TableHead>
                <TableHead></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rules.map((r) => (
                <TableRow key={r.id}>
                  <TableCell className="font-mono text-sm">
                    {r.is_active ? null : <Badge variant="secondary">off</Badge>} {r.name}
                  </TableCell>
                  <TableCell className="text-xs">
                    {(r.trigger as { type?: string }).type ?? "?"}
                  </TableCell>
                  <TableCell>{r.priority}</TableCell>
                  <TableCell className="text-xs">{r.conditions.length}</TableCell>
                  <TableCell className="text-xs">{r.actions.length}</TableCell>
                  <TableCell className="text-xs">{(r.account_tags || []).join(", ")}</TableCell>
                  <TableCell>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => void remove(r.id)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}

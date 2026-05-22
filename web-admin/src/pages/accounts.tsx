import { Fragment, useState, useCallback } from "react";
import { useApp } from "@/components/app-provider";
import { apiFetch } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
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
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import {
  Plus,
  Pause,
  Play,
  RefreshCw,
  LogIn,
  Lock,
  Unlink,
  Settings2,
  ChevronRight,
  ChevronLeft,
  Smartphone,
  CheckCircle2,
  XCircle,
  Loader2,
  AlertTriangle,
  Activity,
} from "lucide-react";
import type { Account, ProxyItem, AccountSession, ClientProfile } from "@/types";
import { SessionImportCard } from "@/components/session-import-card";

type WizardStep = 1 | 2 | 3 | 4;

type WizardForm = {
  label: string;
  phone_number: string;
  environment: "test" | "prod";
  is_canary: boolean;
  proxy_id: string | null;
  telegram_api_id: string;
  telegram_api_hash: string;
  device_label: string;
  system_version: string;
  app_version: string;
  lang_code: string;
  code: string;
  password: string;
};

const defaultForm: WizardForm = {
  label: "",
  phone_number: "",
  environment: "test",
  is_canary: false,
  proxy_id: null,
  telegram_api_id: "",
  telegram_api_hash: "",
  device_label: "iPhone 15 Pro",
  system_version: "iOS 17.4",
  app_version: "10.8.1",
  lang_code: "en",
  code: "",
  password: "",
};

const osPresets: Record<
  string,
  { device_label: string; system_version: string; app_version: string }
> = {
  ios: {
    device_label: "iPhone 15 Pro",
    system_version: "iOS 17.4",
    app_version: "10.8.1",
  },
  android: {
    device_label: "Samsung Galaxy S24",
    system_version: "Android 14",
    app_version: "10.8.1",
  },
};

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    connected:
      "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400",
    paused:
      "bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-400",
    cooldown:
      "bg-orange-100 text-orange-700 dark:bg-orange-950/50 dark:text-orange-400",
    error: "bg-red-100 text-red-700 dark:bg-red-950/50 dark:text-red-400",
    new: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-400",
    auth_pending:
      "bg-blue-100 text-blue-700 dark:bg-blue-950/50 dark:text-blue-400",
    revoked:
      "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-400",
  };
  const labelMap: Record<string, string> = {
    connected: "Online",
    paused: "Paused",
    cooldown: "Flood Wait",
    error: "Error",
    new: "New",
    auth_pending: "Auth Pending",
    revoked: "Revoked",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        styles[status.toLowerCase()] ?? styles.new
      )}
    >
      {labelMap[status.toLowerCase()] ?? status}
    </span>
  );
}

function AuthStepBadge({ step }: { step: string }) {
  const styles: Record<string, string> = {
    idle: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-400",
    code_requested:
      "bg-blue-100 text-blue-700 dark:bg-blue-950/50 dark:text-blue-400",
    password_required:
      "bg-orange-100 text-orange-700 dark:bg-orange-950/50 dark:text-orange-400",
    authorized:
      "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400",
    failed: "bg-red-100 text-red-700 dark:bg-red-950/50 dark:text-red-400",
  };
  const labelMap: Record<string, string> = {
    idle: "Idle",
    code_requested: "Code Requested",
    password_required: "Password Required",
    authorized: "Authorized",
    failed: "Failed",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        styles[step.toLowerCase()] ?? styles.idle
      )}
    >
      {labelMap[step.toLowerCase()] ?? step}
    </span>
  );
}

function StepIndicator({ step }: { step: WizardStep }) {
  const steps = [1, 2, 3, 4];
  const labels = ["Account", "Profile", "Auth Code", "2FA"];
  return (
    <div className="mb-6">
      <div className="flex items-center justify-between">
        {steps.map((s, idx) => (
          <div key={s} className="flex flex-1 items-center">
            <div className="flex flex-col items-center">
              <div
                className={cn(
                  "flex h-8 w-8 items-center justify-center rounded-full border-2 text-sm font-semibold transition-colors",
                  s < step &&
                    "border-primary bg-primary text-primary-foreground",
                  s === step &&
                    "border-primary bg-background text-primary",
                  s > step &&
                    "border-muted-foreground/30 bg-background text-muted-foreground"
                )}
              >
                {s < step ? (
                  <CheckCircle2 className="h-4 w-4" />
                ) : (
                  s
                )}
              </div>
              <span
                className={cn(
                  "mt-1.5 text-xs font-medium",
                  s <= step ? "text-foreground" : "text-muted-foreground"
                )}
              >
                {labels[idx]}
              </span>
            </div>
            {idx < steps.length - 1 && (
              <div
                className={cn(
                  "mx-2 h-0.5 flex-1 rounded-full",
                  s < step ? "bg-primary" : "bg-muted"
                )}
              />
            )}
          </div>
        ))}
      </div>
      <Progress
        value={((step - 1) / 3) * 100}
        className="mt-4 h-1.5"
      />
    </div>
  );
}

export function AccountsPage() {
  const { data, loading, error, refresh } = useApp();
  const [wizardOpen, setWizardOpen] = useState(false);
  const [step, setStep] = useState<WizardStep>(1);
  const [form, setForm] = useState<WizardForm>(defaultForm);
  const [accountId, setAccountId] = useState<string | null>(null);
  const [codeSent, setCodeSent] = useState(false);
  const [wizardSuccess, setWizardSuccess] = useState(false);
  const [wizardError, setWizardError] = useState<string | null>(null);
  const [wizardSubmitting, setWizardSubmitting] = useState(false);
  /** Inline Telegram login (after account already exists). */
  const [loginCodeByAccount, setLoginCodeByAccount] = useState<
    Record<string, string>
  >({});
  const [loginPasswordByAccount, setLoginPasswordByAccount] = useState<
    Record<string, string>
  >({});
  const [authBusyId, setAuthBusyId] = useState<string | null>(null);
  const [authFlowError, setAuthFlowError] = useState<string | null>(null);
  /** Shown after account toolbar actions (lock, proxy, etc.). */
  const [actionNotice, setActionNotice] = useState<string | null>(null);

  /** Inline client profile (required before POST /auth/start). */
  const [profilePanelAccountId, setProfilePanelAccountId] = useState<
    string | null
  >(null);
  const [profileFormInline, setProfileFormInline] = useState({
    device_label: defaultForm.device_label,
    system_version: defaultForm.system_version,
    app_version: defaultForm.app_version,
    lang_code: defaultForm.lang_code,
  });
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);

  const updateForm = useCallback(
    <K extends keyof WizardForm>(key: K, value: WizardForm[K]) => {
      setForm((prev) => ({ ...prev, [key]: value }));
    },
    []
  );

  const resetWizard = useCallback(() => {
    setWizardOpen(false);
    setStep(1);
    setForm(defaultForm);
    setAccountId(null);
    setCodeSent(false);
    setWizardSuccess(false);
    setWizardError(null);
    setWizardSubmitting(false);
  }, []);

  const handleCreateAccount = useCallback(async () => {
    setWizardSubmitting(true);
    setWizardError(null);
    try {
      const apiIdTrim = form.telegram_api_id.trim();
      const apiHashTrim = form.telegram_api_hash.trim();
      const account = await apiFetch<Account>("/accounts", {
        method: "POST",
        body: JSON.stringify({
          label: form.label,
          phone_number: form.phone_number,
          environment: form.environment,
          is_canary: form.is_canary,
          telegram_api_id: apiIdTrim ? Number(apiIdTrim) : null,
          telegram_api_hash: apiHashTrim || null,
        }),
      });
      setAccountId(account.id);
      if (form.proxy_id) {
        await apiFetch(`/accounts/${account.id}/proxy`, {
          method: "PUT",
          body: JSON.stringify({ proxy_id: form.proxy_id }),
        });
      }
      setStep(2);
    } catch (err) {
      setWizardError(
        err instanceof Error ? err.message : "Failed to create account"
      );
    } finally {
      setWizardSubmitting(false);
    }
  }, [form]);

  const handleSaveProfile = useCallback(async () => {
    if (!accountId) return;
    setWizardSubmitting(true);
    setWizardError(null);
    try {
      await apiFetch(`/accounts/${accountId}/client-profile`, {
        method: "PUT",
        body: JSON.stringify({
          device_label: form.device_label,
          system_version: form.system_version,
          app_version: form.app_version,
          lang_code: form.lang_code,
          system_lang_code: form.lang_code,
        }),
      });
      setStep(3);
    } catch (err) {
      setWizardError(
        err instanceof Error ? err.message : "Failed to save profile"
      );
    } finally {
      setWizardSubmitting(false);
    }
  }, [accountId, form]);

  const handleSendCode = useCallback(async () => {
    if (!accountId) return;
    setWizardSubmitting(true);
    setWizardError(null);
    try {
      await apiFetch("/auth/start", {
        method: "POST",
        body: JSON.stringify({ account_id: accountId }),
      });
      setCodeSent(true);
    } catch (err) {
      setWizardError(
        err instanceof Error ? err.message : "Failed to send code"
      );
    } finally {
      setWizardSubmitting(false);
    }
  }, [accountId]);

  const handleSubmitCode = useCallback(async () => {
    if (!accountId) return;
    setWizardSubmitting(true);
    setWizardError(null);
    try {
      const res = await apiFetch<{
        account_id: string;
        auth_step: string;
        status: string;
        requires_password: boolean;
        error: string | null;
      }>(`/auth/${accountId}/complete`, {
        method: "POST",
        body: JSON.stringify({ code: form.code }),
      });
      if (res.requires_password) {
        setStep(4);
      } else {
        setWizardSuccess(true);
        await refresh();
      }
    } catch (err) {
      setWizardError(
        err instanceof Error ? err.message : "Failed to submit code"
      );
    } finally {
      setWizardSubmitting(false);
    }
  }, [accountId, form.code, refresh]);

  const handleSubmitPassword = useCallback(async () => {
    if (!accountId) return;
    setWizardSubmitting(true);
    setWizardError(null);
    try {
      await apiFetch(`/auth/${accountId}/complete`, {
        method: "POST",
        body: JSON.stringify({ password: form.password }),
      });
      setWizardSuccess(true);
      await refresh();
    } catch (err) {
      setWizardError(
        err instanceof Error ? err.message : "Failed to submit password"
      );
    } finally {
      setWizardSubmitting(false);
    }
  }, [accountId, form.password, refresh]);

  const handleAction = useCallback(
    async (
      id: string,
      action:
        | "pause"
        | "resume"
        | "reconnect"
        | "relogin"
        | "lock"
        | "unbind_proxy"
    ) => {
      setActionNotice(null);
      try {
        if (action === "lock") {
          await apiFetch(`/accounts/${id}/client-profile/lock`, {
            method: "POST",
          });
          setActionNotice("Профиль клиента зафиксирован (lock).");
        } else if (action === "unbind_proxy") {
          await apiFetch(`/accounts/${id}/proxy`, {
            method: "DELETE",
          });
          setActionNotice("Прокси отвязан.");
        } else {
          await apiFetch(`/accounts/${id}/actions`, {
            method: "POST",
            body: JSON.stringify({ action }),
          });
          setActionNotice("Действие применено.");
        }
        await refresh();
      } catch (err) {
        setActionNotice(
          err instanceof Error ? err.message : "Не удалось выполнить действие"
        );
      }
    },
    [refresh]
  );

  /** Sends SMS/Telegram code via telegram-worker (POST /auth/start). */
  const startTelegramLogin = useCallback(
    async (id: string) => {
      setAuthBusyId(id);
      try {
        await apiFetch("/auth/start", {
          method: "POST",
          body: JSON.stringify({ account_id: id }),
        });
        setAuthFlowError(null);
        await refresh();
      } catch (err) {
        setAuthFlowError(
          err instanceof Error ? err.message : "Failed to start Telegram login"
        );
      } finally {
        setAuthBusyId(null);
      }
    },
    [refresh]
  );

  const submitInlineAuthComplete = useCallback(
    async (id: string) => {
      setAuthBusyId(id);
      try {
        await apiFetch(`/auth/${id}/complete`, {
          method: "POST",
          body: JSON.stringify({
            code: loginCodeByAccount[id]?.trim() || null,
            password: loginPasswordByAccount[id]?.trim() || null,
          }),
        });
        setAuthFlowError(null);
        await refresh();
      } catch (err) {
        setAuthFlowError(
          err instanceof Error ? err.message : "Failed to complete login"
        );
      } finally {
        setAuthBusyId(null);
      }
    },
    [loginCodeByAccount, loginPasswordByAccount, refresh]
  );

  const openProfilePanel = useCallback(
    (id: string) => {
      setProfileError(null);
      const prof = data?.profiles?.find((p) => p.account_id === id);
      setProfileFormInline({
        device_label: prof?.device_label ?? defaultForm.device_label,
        system_version: prof?.system_version ?? defaultForm.system_version,
        app_version: prof?.app_version ?? defaultForm.app_version,
        lang_code: prof?.lang_code ?? defaultForm.lang_code,
      });
      setProfilePanelAccountId((prev) => (prev === id ? null : id));
    },
    [data?.profiles]
  );

  const saveProfileInline = useCallback(async () => {
    if (!profilePanelAccountId) return;
    setProfileSaving(true);
    setProfileError(null);
    try {
      const lang = profileFormInline.lang_code.trim() || "en";
      await apiFetch(`/accounts/${profilePanelAccountId}/client-profile`, {
        method: "PUT",
        body: JSON.stringify({
          device_label: profileFormInline.device_label.trim(),
          system_version: profileFormInline.system_version.trim(),
          app_version: profileFormInline.app_version.trim(),
          lang_code: lang,
          system_lang_code: lang,
        }),
      });
      await refresh();
      setProfilePanelAccountId(null);
      setAuthFlowError(null);
    } catch (e) {
      setProfileError(
        e instanceof Error ? e.message : "Failed to save client profile"
      );
    } finally {
      setProfileSaving(false);
    }
  }, [profilePanelAccountId, profileFormInline, refresh]);

  const sessionsByAccount = new Map<string, AccountSession>();
  data?.sessions.forEach((s) => sessionsByAccount.set(s.account_id, s));

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex items-center gap-2 text-muted-foreground">
          <Activity className="h-5 w-5 animate-spin" />
          <span className="text-sm font-medium">Loading accounts...</span>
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

  const accounts = data?.accounts ?? [];
  const proxies = data?.proxies ?? [];
  const profilesByAccount = new Map<string, ClientProfile>();
  data?.profiles?.forEach((p) => profilesByAccount.set(p.account_id, p));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Accounts & Auth
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Manage Telegram accounts, client profiles, and authentication.
          </p>
        </div>
        <Button onClick={() => setWizardOpen(true)}>
          <Plus className="mr-2 h-4 w-4" />
          Add Account
        </Button>
      </div>

      <SessionImportCard />

      {wizardOpen && (
        <Card className="border-primary/20">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Smartphone className="h-4 w-4 text-primary" />
              Add New Account
            </CardTitle>
            <CardDescription>
              Complete the steps below to add and authorize a new Telegram
              account.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <StepIndicator step={step} />

            {wizardError && (
              <div className="mb-4 flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-400">
                <XCircle className="h-4 w-4 shrink-0" />
                {wizardError}
              </div>
            )}

            {wizardSuccess ? (
              <div className="flex flex-col items-center justify-center py-8">
                <CheckCircle2 className="h-12 w-12 text-emerald-600 dark:text-emerald-400" />
                <p className="mt-4 text-lg font-semibold">
                  Account authorized successfully
                </p>
                <p className="text-sm text-muted-foreground">
                  The account has been added and is ready to use.
                </p>
                <Button className="mt-6" onClick={resetWizard}>
                  Done
                </Button>
              </div>
            ) : (
              <div className="space-y-4">
                {step === 1 && (
                  <>
                    <div className="space-y-2">
                      <Label htmlFor="label">Label</Label>
                      <Input
                        id="label"
                        placeholder="My Account"
                        value={form.label}
                        onChange={(e) =>
                          updateForm("label", e.target.value)
                        }
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="phone">Phone Number</Label>
                      <Input
                        id="phone"
                        placeholder="+1234567890"
                        value={form.phone_number}
                        onChange={(e) =>
                          updateForm("phone_number", e.target.value)
                        }
                      />
                    </div>
                    <div className="grid gap-4 md:grid-cols-2">
                      <div className="space-y-2">
                        <Label htmlFor="api_id">
                          Telegram api_id{" "}
                          <span className="text-xs text-muted-foreground">
                            (опц., иначе берётся из .env)
                          </span>
                        </Label>
                        <Input
                          id="api_id"
                          inputMode="numeric"
                          placeholder="34983660"
                          value={form.telegram_api_id}
                          onChange={(e) =>
                            updateForm("telegram_api_id", e.target.value)
                          }
                        />
                      </div>
                      <div className="space-y-2">
                        <Label htmlFor="api_hash">Telegram api_hash</Label>
                        <Input
                          id="api_hash"
                          type="password"
                          placeholder="32-символьный hash от my.telegram.org"
                          value={form.telegram_api_hash}
                          onChange={(e) =>
                            updateForm("telegram_api_hash", e.target.value)
                          }
                        />
                      </div>
                    </div>
                    <div className="grid gap-4 md:grid-cols-2">
                      <div className="space-y-2">
                        <Label htmlFor="environment">Environment</Label>
                        <Select
                          value={form.environment}
                          onValueChange={(v) =>
                            updateForm("environment", v as "test" | "prod")
                          }
                        >
                          <SelectTrigger id="environment">
                            <SelectValue placeholder="Select environment" />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="test">Test</SelectItem>
                            <SelectItem value="prod">Production</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div className="space-y-2">
                        <Label htmlFor="proxy">Proxy</Label>
                        <Select
                          value={form.proxy_id ?? "none"}
                          onValueChange={(v) =>
                            updateForm("proxy_id", v === "none" ? null : v)
                          }
                        >
                          <SelectTrigger id="proxy">
                            <SelectValue placeholder="Select proxy" />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="none">None</SelectItem>
                            {proxies.map((proxy) => (
                              <SelectItem key={proxy.id} value={proxy.id}>
                                {proxy.type} {proxy.host}:{proxy.port}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        id="is_canary"
                        type="checkbox"
                        checked={form.is_canary}
                        onChange={(e) =>
                          updateForm("is_canary", e.target.checked)
                        }
                        className="h-4 w-4 rounded border-border text-primary focus:ring-ring"
                      />
                      <Label htmlFor="is_canary" className="font-normal">
                        Canary account
                      </Label>
                    </div>
                  </>
                )}

                {step === 2 && (
                  <>
                    <div className="space-y-2">
                      <Label htmlFor="os">Operating System</Label>
                      <Select
                        value={
                          form.system_version.startsWith("iOS")
                            ? "ios"
                            : "android"
                        }
                        onValueChange={(v) => {
                          const preset = osPresets[v];
                          if (preset) {
                            updateForm("device_label", preset.device_label);
                            updateForm("system_version", preset.system_version);
                            updateForm("app_version", preset.app_version);
                          }
                        }}
                      >
                        <SelectTrigger id="os">
                          <SelectValue placeholder="Select OS" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="ios">iOS</SelectItem>
                          <SelectItem value="android">Android</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="device_label">Device Model</Label>
                      <Input
                        id="device_label"
                        value={form.device_label}
                        onChange={(e) =>
                          updateForm("device_label", e.target.value)
                        }
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="system_version">OS Version</Label>
                      <Input
                        id="system_version"
                        value={form.system_version}
                        onChange={(e) =>
                          updateForm("system_version", e.target.value)
                        }
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="app_version">App Version</Label>
                      <Input
                        id="app_version"
                        value={form.app_version}
                        onChange={(e) =>
                          updateForm("app_version", e.target.value)
                        }
                      />
                    </div>
                  </>
                )}

                {step === 3 && (
                  <div className="space-y-4">
                    {!codeSent ? (
                      <div className="flex flex-col items-center justify-center py-6">
                        <p className="text-sm text-muted-foreground">
                          Send an authentication code to the phone number.
                        </p>
                        <Button
                          className="mt-4"
                          onClick={handleSendCode}
                          disabled={wizardSubmitting}
                        >
                          {wizardSubmitting && (
                            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          )}
                          Send Code
                        </Button>
                      </div>
                    ) : (
                      <div className="space-y-4">
                        <div className="rounded-md border border-blue-200 bg-blue-50 p-3 text-sm text-blue-700 dark:border-blue-900 dark:bg-blue-950/30 dark:text-blue-400">
                          Code has been sent. Enter the code you received on
                          your device.
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="code">Authentication Code</Label>
                          <Input
                            id="code"
                            placeholder="12345"
                            value={form.code}
                            onChange={(e) =>
                              updateForm("code", e.target.value)
                            }
                          />
                        </div>
                        <Button
                          onClick={handleSubmitCode}
                          disabled={!form.code || wizardSubmitting}
                        >
                          {wizardSubmitting && (
                            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          )}
                          Submit Code
                        </Button>
                      </div>
                    )}
                  </div>
                )}

                {step === 4 && (
                  <div className="space-y-4">
                    <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-700 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-400">
                      Two-factor authentication is enabled. Enter your 2FA
                      password to complete authorization.
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="password">2FA Password</Label>
                      <Input
                        id="password"
                        type="password"
                        placeholder="Your password"
                        value={form.password}
                        onChange={(e) =>
                          updateForm("password", e.target.value)
                        }
                      />
                    </div>
                    <Button
                      onClick={handleSubmitPassword}
                      disabled={!form.password || wizardSubmitting}
                    >
                      {wizardSubmitting && (
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      )}
                      Complete Authorization
                    </Button>
                  </div>
                )}
              </div>
            )}
          </CardContent>
          {!wizardSuccess && (
            <CardFooter className="flex justify-between">
              <Button
                variant="outline"
                onClick={() => {
                  if (step === 1) {
                    resetWizard();
                  } else {
                    setStep((s) => (s - 1) as WizardStep);
                  }
                }}
                disabled={wizardSubmitting}
              >
                <ChevronLeft className="mr-2 h-4 w-4" />
                {step === 1 ? "Cancel" : "Back"}
              </Button>
              {step === 1 && (
                <Button
                  onClick={handleCreateAccount}
                  disabled={
                    !form.label || !form.phone_number || wizardSubmitting
                  }
                >
                  {wizardSubmitting ? (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  ) : (
                    <ChevronRight className="mr-2 h-4 w-4" />
                  )}
                  Next
                </Button>
              )}
              {step === 2 && (
                <Button
                  onClick={handleSaveProfile}
                  disabled={
                    !form.device_label ||
                    !form.system_version ||
                    !form.app_version ||
                    wizardSubmitting
                  }
                >
                  {wizardSubmitting ? (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  ) : (
                    <ChevronRight className="mr-2 h-4 w-4" />
                  )}
                  Next
                </Button>
              )}
              {(step === 3 || step === 4) && <div />}
            </CardFooter>
          )}
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Accounts</CardTitle>
          <CardDescription>
            {accounts.length} account{accounts.length !== 1 ? "s" : ""}{" "}
            configured
          </CardDescription>
        </CardHeader>
        <CardContent>
          {authFlowError && (
            <div className="mb-4 flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-400">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              {authFlowError}
            </div>
          )}
          {profileError && (
            <div className="mb-4 flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-400">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              {profileError}
            </div>
          )}
          {actionNotice && (
            <div
              className={cn(
                "mb-4 rounded-md border p-3 text-sm",
                actionNotice.startsWith("{") || actionNotice.includes("401")
                  ? "border-red-200 bg-red-50 text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-400"
                  : "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/30 dark:text-emerald-200"
              )}
            >
              {actionNotice}
            </div>
          )}
          {accounts.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-sm text-muted-foreground">
              No accounts configured yet.
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Label</TableHead>
                  <TableHead>Phone</TableHead>
                  <TableHead>Environment</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Auth Step</TableHead>
                  <TableHead>Listener</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {accounts.map((account) => {
                  const session = sessionsByAccount.get(account.id);
                  const authStep = session?.auth_step ?? "idle";
                  return (
                    <Fragment key={account.id}>
                      <TableRow>
                      <TableCell className="font-medium">
                        {account.label}
                        {account.is_canary && (
                          <Badge variant="outline" className="ml-2">
                            Canary
                          </Badge>
                        )}
                        {!profilesByAccount.has(account.id) && (
                          <Badge
                            variant="outline"
                            className="ml-2 border-amber-300 text-amber-800 dark:border-amber-800 dark:text-amber-200"
                          >
                            Нет профиля
                          </Badge>
                        )}
                      </TableCell>
                      <TableCell>{account.phone_number}</TableCell>
                      <TableCell>
                        <span className="text-xs font-medium uppercase tracking-wider">
                          {account.environment}
                        </span>
                      </TableCell>
                      <TableCell>
                        <StatusBadge status={account.status} />
                      </TableCell>
                      <TableCell>
                        <AuthStepBadge step={authStep} />
                      </TableCell>
                      <TableCell>
                        {session?.listener_running ? (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Running
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground">
                            <XCircle className="h-3.5 w-3.5" />
                            Stopped
                          </span>
                        )}
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="flex items-center justify-end gap-1">
                          {account.status === "connected" && (
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-8 w-8"
                              title="Pause"
                              onClick={() =>
                                handleAction(account.id, "pause")
                              }
                            >
                              <Pause className="h-4 w-4" />
                            </Button>
                          )}
                          {account.status === "paused" && (
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-8 w-8"
                              title="Resume"
                              onClick={() =>
                                handleAction(account.id, "resume")
                              }
                            >
                              <Play className="h-4 w-4" />
                            </Button>
                          )}
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-8 w-8"
                            title="Reconnect"
                            onClick={() =>
                              handleAction(account.id, "reconnect")
                            }
                          >
                            <RefreshCw className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-8 w-8"
                            title="Профиль клиента (Telethon): сохраните до входа"
                            onClick={() => openProfilePanel(account.id)}
                          >
                            <Settings2
                              className={cn(
                                "h-4 w-4",
                                !profilesByAccount.has(account.id) &&
                                  "text-amber-600 dark:text-amber-400"
                              )}
                            />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-8 w-8"
                            title="Send Telegram login code"
                            disabled={authBusyId === account.id}
                            onClick={() => void startTelegramLogin(account.id)}
                          >
                            {authBusyId === account.id ? (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                              <LogIn className="h-4 w-4" />
                            )}
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-8 w-8"
                            title="Lock Profile"
                            onClick={() =>
                              handleAction(account.id, "lock")
                            }
                          >
                            <Lock className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-8 w-8"
                            title="Unbind Proxy"
                            onClick={() =>
                              handleAction(account.id, "unbind_proxy")
                            }
                          >
                            <Unlink className="h-4 w-4" />
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                    {profilePanelAccountId === account.id && (
                      <TableRow className="bg-muted/30 hover:bg-muted/30">
                        <TableCell colSpan={7} className="py-4">
                          <div className="space-y-4">
                            <p className="text-sm text-muted-foreground">
                              Эти поля имитируют устройство в Telegram (как в
                              мастере добавления, шаг Profile). Сохраните, затем
                              нажмите кнопку входа.
                            </p>
                            <div className="grid gap-4 md:grid-cols-2">
                              <div className="space-y-2">
                                <Label>ОС (шаблон)</Label>
                                <Select
                                  value={
                                    profileFormInline.system_version.startsWith(
                                      "iOS"
                                    )
                                      ? "ios"
                                      : "android"
                                  }
                                  onValueChange={(v) => {
                                    const preset = osPresets[v];
                                    if (preset) {
                                      setProfileFormInline((prev) => ({
                                        ...prev,
                                        device_label: preset.device_label,
                                        system_version: preset.system_version,
                                        app_version: preset.app_version,
                                      }));
                                    }
                                  }}
                                >
                                  <SelectTrigger>
                                    <SelectValue placeholder="ОС" />
                                  </SelectTrigger>
                                  <SelectContent>
                                    <SelectItem value="ios">iOS</SelectItem>
                                    <SelectItem value="android">
                                      Android
                                    </SelectItem>
                                  </SelectContent>
                                </Select>
                              </div>
                              <div className="space-y-2">
                                <Label htmlFor={`plang-${account.id}`}>
                                  Язык (lang_code)
                                </Label>
                                <Input
                                  id={`plang-${account.id}`}
                                  value={profileFormInline.lang_code}
                                  onChange={(e) =>
                                    setProfileFormInline((prev) => ({
                                      ...prev,
                                      lang_code: e.target.value,
                                    }))
                                  }
                                  placeholder="en"
                                />
                              </div>
                            </div>
                            <div className="grid gap-4 md:grid-cols-3">
                              <div className="space-y-2">
                                <Label htmlFor={`pdev-${account.id}`}>
                                  Модель устройства
                                </Label>
                                <Input
                                  id={`pdev-${account.id}`}
                                  value={profileFormInline.device_label}
                                  onChange={(e) =>
                                    setProfileFormInline((prev) => ({
                                      ...prev,
                                      device_label: e.target.value,
                                    }))
                                  }
                                />
                              </div>
                              <div className="space-y-2">
                                <Label htmlFor={`pos-${account.id}`}>
                                  Версия ОС
                                </Label>
                                <Input
                                  id={`pos-${account.id}`}
                                  value={profileFormInline.system_version}
                                  onChange={(e) =>
                                    setProfileFormInline((prev) => ({
                                      ...prev,
                                      system_version: e.target.value,
                                    }))
                                  }
                                />
                              </div>
                              <div className="space-y-2">
                                <Label htmlFor={`papp-${account.id}`}>
                                  Версия приложения TG
                                </Label>
                                <Input
                                  id={`papp-${account.id}`}
                                  value={profileFormInline.app_version}
                                  onChange={(e) =>
                                    setProfileFormInline((prev) => ({
                                      ...prev,
                                      app_version: e.target.value,
                                    }))
                                  }
                                />
                              </div>
                            </div>
                            <div className="flex flex-wrap gap-2">
                              <Button
                                onClick={() => void saveProfileInline()}
                                disabled={
                                  profileSaving ||
                                  !profileFormInline.device_label.trim() ||
                                  !profileFormInline.system_version.trim() ||
                                  !profileFormInline.app_version.trim()
                                }
                              >
                                {profileSaving && (
                                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                                )}
                                Сохранить профиль
                              </Button>
                              <Button
                                variant="outline"
                                onClick={() => {
                                  setProfilePanelAccountId(null);
                                  setProfileError(null);
                                }}
                                disabled={profileSaving}
                              >
                                Отмена
                              </Button>
                            </div>
                          </div>
                        </TableCell>
                      </TableRow>
                    )}
                    {(authStep === "code_requested" ||
                      authStep === "password_required") && (
                      <TableRow className="bg-muted/30 hover:bg-muted/30">
                        <TableCell colSpan={7} className="py-4">
                          <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
                            {authStep === "code_requested" && (
                              <div className="flex-1 space-y-2">
                                <Label htmlFor={`code-${account.id}`}>
                                  Код из SMS / Telegram
                                </Label>
                                <Input
                                  id={`code-${account.id}`}
                                  value={loginCodeByAccount[account.id] ?? ""}
                                  onChange={(e) =>
                                    setLoginCodeByAccount((prev) => ({
                                      ...prev,
                                      [account.id]: e.target.value,
                                    }))
                                  }
                                  placeholder="Например 12345"
                                />
                              </div>
                            )}
                            {authStep === "password_required" && (
                              <div className="flex-1 space-y-2">
                                <Label htmlFor={`pw-${account.id}`}>
                                  Пароль 2FA
                                </Label>
                                <Input
                                  id={`pw-${account.id}`}
                                  type="password"
                                  value={
                                    loginPasswordByAccount[account.id] ?? ""
                                  }
                                  onChange={(e) =>
                                    setLoginPasswordByAccount((prev) => ({
                                      ...prev,
                                      [account.id]: e.target.value,
                                    }))
                                  }
                                />
                              </div>
                            )}
                            <Button
                              onClick={() =>
                                void submitInlineAuthComplete(account.id)
                              }
                              disabled={
                                authBusyId === account.id ||
                                (authStep === "code_requested" &&
                                  !loginCodeByAccount[account.id]?.trim()) ||
                                (authStep === "password_required" &&
                                  !loginPasswordByAccount[account.id]?.trim())
                              }
                            >
                              {authBusyId === account.id ? (
                                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                              ) : null}
                              Подтвердить вход
                            </Button>
                          </div>
                          <p className="mt-2 text-xs text-muted-foreground">
                            Если после кнопки входа шаг не стал «Code
                            Requested», нажмите «Обновить» в меню: воркер
                            обрабатывает очередь асинхронно. Нужен сохранённый
                            профиль клиента (мастер, шаг Profile).
                          </p>
                        </TableCell>
                      </TableRow>
                    )}
                  </Fragment>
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

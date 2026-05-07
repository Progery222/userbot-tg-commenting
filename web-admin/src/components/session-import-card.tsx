import { useCallback, useRef, useState } from "react";
import { useApp } from "@/components/app-provider";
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
import { Upload, FileArchive, FileCode2, FileText } from "lucide-react";

type ImportMode = "tdata" | "session_file" | "string";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
  "http://localhost:8080";

const MODE_INFO: Record<ImportMode, { label: string; hint: string; icon: React.ComponentType<{className?: string}> }> = {
  tdata: {
    label: "TData (zip)",
    hint: "Архив с папкой tdata из Telegram Desktop",
    icon: FileArchive,
  },
  session_file: {
    label: ".session (SQLite)",
    hint: "Файл SQLite-сессии Telethon/Pyrogram",
    icon: FileCode2,
  },
  string: {
    label: "String session",
    hint: "Текстовая Telethon-строка (ToTelethon).save(...)",
    icon: FileText,
  },
};

export function SessionImportCard() {
  const { adminToken, refresh } = useApp();
  const [mode, setMode] = useState<ImportMode>("tdata");
  const [file, setFile] = useState<File | null>(null);
  const [stringSession, setStringSession] = useState("");
  const [label, setLabel] = useState("");
  const [phone, setPhone] = useState("");
  const [apiId, setApiId] = useState("");
  const [apiHash, setApiHash] = useState("");
  const [deviceLabel, setDeviceLabel] = useState("iPhone 15 Pro");
  const [systemVersion, setSystemVersion] = useState("iOS 17.4");
  const [appVersion, setAppVersion] = useState("10.8.1");
  const [langCode, setLangCode] = useState("en");
  const [env, setEnv] = useState<"test" | "prod">("prod");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const onDrop = useCallback((e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
    const f = e.dataTransfer.files?.[0];
    if (f) setFile(f);
  }, []);

  const submit = useCallback(async () => {
    setError(null);
    setMessage(null);
    if (!label || !phone || !apiId || !apiHash) {
      setError("Заполни label, phone_number, api_id и api_hash");
      return;
    }
    setBusy(true);
    try {
      let url = "";
      let body: BodyInit;
      const headers: Record<string, string> = { "X-Admin-Token": adminToken };
      if (mode === "string") {
        url = `${API_BASE}/accounts/import/string-session`;
        headers["Content-Type"] = "application/json";
        body = JSON.stringify({
          label,
          phone_number: phone,
          session_string: stringSession,
          environment: env,
          telegram_api_id: Number(apiId),
          telegram_api_hash: apiHash,
          device_label: deviceLabel,
          system_version: systemVersion,
          app_version: appVersion,
          lang_code: langCode,
        });
      } else {
        if (!file) {
          setError("Перетащи файл в поле или выбери его кнопкой");
          setBusy(false);
          return;
        }
        url = `${API_BASE}${
          mode === "tdata" ? "/accounts/import/tdata" : "/accounts/import/session-file"
        }`;
        const fd = new FormData();
        fd.append("file", file);
        fd.append("label", label);
        if (mode === "tdata") fd.append("phone_number", phone);
        fd.append("environment", env);
        fd.append("telegram_api_id", apiId);
        fd.append("telegram_api_hash", apiHash);
        fd.append("device_label", deviceLabel);
        fd.append("system_version", systemVersion);
        fd.append("app_version", appVersion);
        fd.append("lang_code", langCode);
        body = fd;
      }
      const resp = await fetch(url, { method: "POST", headers, body });
      if (!resp.ok) {
        const text = await resp.text();
        throw new Error(text || `${resp.status}`);
      }
      const data = await resp.json();
      setMessage(`Импортирован аккаунт ${data.label} (${data.id})`);
      setFile(null);
      setStringSession("");
      void refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }, [
    adminToken,
    apiHash,
    apiId,
    appVersion,
    deviceLabel,
    env,
    file,
    label,
    langCode,
    mode,
    phone,
    refresh,
    stringSession,
    systemVersion,
  ]);

  const Icon = MODE_INFO[mode].icon;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Upload className="h-5 w-5" /> Импорт сессии аккаунта
        </CardTitle>
        <CardDescription>{MODE_INFO[mode].hint}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {(Object.keys(MODE_INFO) as ImportMode[]).map((m) => {
            const I = MODE_INFO[m].icon;
            return (
              <Button
                key={m}
                variant={m === mode ? "default" : "outline"}
                size="sm"
                onClick={() => setMode(m)}
                type="button"
              >
                <I className="mr-2 h-4 w-4" /> {MODE_INFO[m].label}
              </Button>
            );
          })}
        </div>

        {mode === "string" ? (
          <div className="space-y-2">
            <Label>String session</Label>
            <textarea
              value={stringSession}
              onChange={(e) => setStringSession(e.target.value)}
              rows={4}
              className="w-full rounded border bg-background p-2 text-sm font-mono"
              placeholder="1BJWap1wBu..."
            />
          </div>
        ) : (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={onDrop}
            onClick={() => inputRef.current?.click()}
            className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded border-2 border-dashed p-8 text-center transition ${
              dragOver ? "border-primary bg-accent" : "border-muted-foreground/30"
            }`}
          >
            <Icon className="h-10 w-10 opacity-60" />
            <div className="text-sm">
              {file ? (
                <span className="font-mono">{file.name} ({Math.round(file.size / 1024)} KB)</span>
              ) : (
                <>
                  Перетащи файл сюда или <span className="underline">кликни</span>
                </>
              )}
            </div>
            <input
              ref={inputRef}
              type="file"
              accept={mode === "tdata" ? ".zip" : ".session"}
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="hidden"
            />
          </div>
        )}

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <div>
            <Label>label</Label>
            <Input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="main" />
          </div>
          <div>
            <Label>phone_number</Label>
            <Input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+79991234567" />
          </div>
          <div>
            <Label>telegram_api_id</Label>
            <Input value={apiId} onChange={(e) => setApiId(e.target.value)} placeholder="34983660" />
          </div>
          <div>
            <Label>telegram_api_hash</Label>
            <Input value={apiHash} onChange={(e) => setApiHash(e.target.value)} placeholder="hash..." />
          </div>
          <div>
            <Label>device_label</Label>
            <Input value={deviceLabel} onChange={(e) => setDeviceLabel(e.target.value)} />
          </div>
          <div>
            <Label>system_version</Label>
            <Input value={systemVersion} onChange={(e) => setSystemVersion(e.target.value)} />
          </div>
          <div>
            <Label>app_version</Label>
            <Input value={appVersion} onChange={(e) => setAppVersion(e.target.value)} />
          </div>
          <div>
            <Label>lang_code</Label>
            <Input value={langCode} onChange={(e) => setLangCode(e.target.value)} />
          </div>
          <div>
            <Label>environment</Label>
            <select
              value={env}
              onChange={(e) => setEnv(e.target.value as "test" | "prod")}
              className="block w-full rounded border bg-background p-2 text-sm"
            >
              <option value="test">test</option>
              <option value="prod">prod</option>
            </select>
          </div>
        </div>

        {error ? <div className="text-sm text-destructive">{error}</div> : null}
        {message ? <div className="text-sm text-emerald-600">{message}</div> : null}

        <Button onClick={submit} disabled={busy}>
          {busy ? "Импортирую…" : "Импортировать"}
        </Button>
      </CardContent>
    </Card>
  );
}

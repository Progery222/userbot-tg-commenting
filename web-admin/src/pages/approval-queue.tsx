import { useState, useMemo, useCallback } from "react";
import { useApp } from "@/components/app-provider";
import { apiFetch } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/textarea";
import { Separator } from "@/components/ui/separator";
import {
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
  XCircle,
  Pencil,
  Save,
  RotateCcw,
  Inbox,
  MessageCircle,
  User,
  Phone,
  Server,
  Fingerprint,
} from "lucide-react";

export function ApprovalQueuePage() {
  const { data, refresh, loading } = useApp();
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [isEditing, setIsEditing] = useState(false);
  const [editValue, setEditValue] = useState("");
  const [actionLoading, setActionLoading] = useState(false);

  const pendingDrafts = useMemo(() => {
    if (!data) return [];
    const pendingTaskDraftIds = new Set(
      data.approvalTasks
        .filter((t) => t.status === "pending")
        .map((t) => t.draft_id)
    );
    return data.drafts.filter(
      (d) => d.status === "pending" && pendingTaskDraftIds.has(d.id)
    );
  }, [data]);

  const currentDraft = pendingDrafts[selectedIndex];

  const currentAccount = useMemo(() => {
    if (!data || !currentDraft) return null;
    return data.accounts.find((a) => a.id === currentDraft.account_id) ?? null;
  }, [data, currentDraft]);

  const goPrev = useCallback(() => {
    setSelectedIndex((i) => Math.max(0, i - 1));
    setIsEditing(false);
  }, []);

  const goNext = useCallback(() => {
    setSelectedIndex((i) => Math.min(pendingDrafts.length - 1, i + 1));
    setIsEditing(false);
  }, [pendingDrafts.length]);

  const handleApprove = useCallback(async () => {
    if (!currentDraft) return;
    setActionLoading(true);
    try {
      await apiFetch<void>(`/drafts/${currentDraft.id}/approve`, {
        method: "POST",
      });
      await refresh();
      setSelectedIndex((i) => Math.max(0, Math.min(i, pendingDrafts.length - 2)));
    } finally {
      setActionLoading(false);
    }
  }, [currentDraft, pendingDrafts.length, refresh]);

  const handleReject = useCallback(async () => {
    if (!currentDraft) return;
    setActionLoading(true);
    try {
      await apiFetch<void>(`/drafts/${currentDraft.id}/reject`, {
        method: "POST",
      });
      await refresh();
      setSelectedIndex((i) => Math.max(0, Math.min(i, pendingDrafts.length - 2)));
    } finally {
      setActionLoading(false);
    }
  }, [currentDraft, pendingDrafts.length, refresh]);

  const handleStartEdit = useCallback(() => {
    if (!currentDraft) return;
    setEditValue(currentDraft.content ?? "");
    setIsEditing(true);
  }, [currentDraft]);

  const handleSave = useCallback(async () => {
    if (!currentDraft) return;
    setActionLoading(true);
    try {
      await apiFetch<void>(`/drafts/${currentDraft.id}`, {
        method: "PUT",
        body: JSON.stringify({ content: editValue }),
      });
      await refresh();
      setIsEditing(false);
    } finally {
      setActionLoading(false);
    }
  }, [currentDraft, editValue, refresh]);

  const handleCancelEdit = useCallback(() => {
    setIsEditing(false);
    setEditValue("");
  }, []);

  if (!data || loading) {
    return (
      <div className="flex h-full items-center justify-center text-muted-foreground">
        Loading...
      </div>
    );
  }

  if (pendingDrafts.length === 0) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-4 text-muted-foreground">
        <Inbox className="h-16 w-16 opacity-50" />
        <div className="text-xl font-semibold">No pending drafts</div>
        <p className="text-sm">All approval tasks have been processed.</p>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col gap-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Approval Queue</h1>
          <p className="text-sm text-muted-foreground">
            Review and moderate LLM-generated comment drafts
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant="secondary">
            {selectedIndex + 1} / {pendingDrafts.length}
          </Badge>
          <div className="flex items-center gap-1">
            <Button
              variant="outline"
              size="icon"
              onClick={goPrev}
              disabled={selectedIndex === 0 || actionLoading}
            >
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <Button
              variant="outline"
              size="icon"
              onClick={goNext}
              disabled={selectedIndex === pendingDrafts.length - 1 || actionLoading}
            >
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </div>

      <Separator />

      {/* Split screen */}
      <div className="flex flex-1 gap-4 overflow-hidden">
        {/* Left panel: Target Channel Post */}
        <div className="flex w-1/2 flex-col gap-3 overflow-auto">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
            Target Channel Post
          </h2>

          {/* Telegram-style incoming message card */}
          <div className="flex-1">
            <div className="relative inline-block w-full max-w-md">
              <div className="rounded-2xl rounded-tl-sm bg-[#F5F5F5] p-4 text-[#212121] dark:bg-[#1E2A3A] dark:text-white">
                {/* Channel name row */}
                <div className="mb-2 flex items-center gap-2">
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-primary-foreground text-xs font-bold">
                    {currentAccount?.label?.charAt(0).toUpperCase() ?? "?"}
                  </div>
                  <div className="flex flex-col">
                    <span className="text-sm font-bold">
                      {currentAccount?.label ?? "Unknown Channel"}
                    </span>
                    <span className="text-xs opacity-60">
                      {currentAccount?.environment ?? "unknown"}
                    </span>
                  </div>
                </div>

                <Separator className="my-2 bg-black/10 dark:bg-white/10" />

                {/* Metadata as message content */}
                <div className="space-y-2 text-sm">
                  <div className="flex items-center gap-2 opacity-80">
                    <Fingerprint className="h-3.5 w-3.5" />
                    <span className="font-mono text-xs">{currentDraft?.id}</span>
                  </div>
                  <div className="flex items-center gap-2 opacity-80">
                    <User className="h-3.5 w-3.5" />
                    <span>{currentAccount?.label ?? "N/A"}</span>
                  </div>
                  <div className="flex items-center gap-2 opacity-80">
                    <Phone className="h-3.5 w-3.5" />
                    <span>{currentAccount?.phone_number ?? "N/A"}</span>
                  </div>
                  <div className="flex items-center gap-2 opacity-80">
                    <Server className="h-3.5 w-3.5" />
                    <span>{currentAccount?.environment ?? "N/A"}</span>
                  </div>
                </div>

                {/* Timestamp */}
                <div className="mt-3 text-right text-xs opacity-50">
                  {new Date().toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </div>
              </div>

              {/* Tail */}
              <div className="absolute -left-[6px] top-0 h-4 w-4">
                <div className="h-full w-full bg-[#F5F5F5] dark:bg-[#1E2A3A]" 
                     style={{ clipPath: "polygon(100% 0, 100% 100%, 0 0)" }} />
              </div>
            </div>

            {/* Additional metadata card */}
            <Card className="mt-4">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Account Details</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Status</span>
                  <Badge variant={currentAccount?.status === "active" ? "default" : "secondary"}>
                    {currentAccount?.status ?? "unknown"}
                  </Badge>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Canary</span>
                  <span>{currentAccount?.is_canary ? "Yes" : "No"}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Last Seen</span>
                  <span className="text-muted-foreground">
                    {currentAccount?.last_seen_at
                      ? new Date(currentAccount.last_seen_at).toLocaleString()
                      : "Never"}
                  </span>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>

        {/* Right panel: Draft comment */}
        <div className="flex w-1/2 flex-col gap-3 overflow-auto">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
            LLM-Generated Draft
          </h2>

          <div className="flex flex-1 flex-col justify-between">
            <div className="flex flex-1 flex-col items-end justify-center gap-4">
              {!isEditing ? (
                <>
                  {/* Telegram-style outgoing bubble */}
                  <div className="relative inline-block max-w-[85%]">
                    <div className="rounded-2xl rounded-br-sm bg-[#E3F2FD] px-5 py-4 text-[#0D47A1] dark:bg-[#2B5278] dark:text-white">
                      <div className="flex items-center gap-2 pb-2 text-xs font-semibold opacity-70">
                        <MessageCircle className="h-3.5 w-3.5" />
                        Draft Comment
                      </div>
                      <p className="whitespace-pre-wrap text-sm leading-relaxed">
                        {currentDraft?.content ?? "(no content)"}
                      </p>
                      <div className="mt-2 text-right text-xs opacity-50">
                        {new Date().toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </div>
                    </div>
                    {/* Tail */}
                    <div className="absolute -bottom-[6px] right-0 h-4 w-4">
                      <div
                        className="h-full w-full bg-[#E3F2FD] dark:bg-[#2B5278]"
                        style={{
                          clipPath: "polygon(0 100%, 100% 0, 100% 100%)",
                          borderBottomRightRadius: "100%",
                        }}
                      />
                    </div>
                  </div>
                </>
              ) : (
                <div className="w-full max-w-md">
                  <Textarea
                    value={editValue}
                    onChange={(e) => setEditValue(e.target.value)}
                    rows={6}
                    className="resize-none"
                    placeholder="Edit draft comment..."
                    disabled={actionLoading}
                  />
                </div>
              )}
            </div>

            {/* Action buttons */}
            <div className="mt-4 flex flex-wrap items-center gap-2">
              {!isEditing ? (
                <>
                  <Button
                    onClick={handleApprove}
                    disabled={actionLoading}
                    className="bg-emerald-600 text-white hover:bg-emerald-700"
                  >
                    <CheckCircle2 className="mr-2 h-4 w-4" />
                    Approve & Publish
                  </Button>
                  <Button
                    variant="outline"
                    onClick={handleStartEdit}
                    disabled={actionLoading}
                    className="border-blue-500 text-blue-500 hover:bg-blue-500/10"
                  >
                    <Pencil className="mr-2 h-4 w-4" />
                    Edit Draft
                  </Button>
                  <Button
                    variant="outline"
                    onClick={handleReject}
                    disabled={actionLoading}
                    className="border-red-500 text-red-500 hover:bg-red-500/10"
                  >
                    <XCircle className="mr-2 h-4 w-4" />
                    Reject
                  </Button>
                </>
              ) : (
                <>
                  <Button
                    onClick={handleSave}
                    disabled={actionLoading}
                    className="bg-blue-600 text-white hover:bg-blue-700"
                  >
                    <Save className="mr-2 h-4 w-4" />
                    Save
                  </Button>
                  <Button
                    variant="outline"
                    onClick={handleCancelEdit}
                    disabled={actionLoading}
                  >
                    <RotateCcw className="mr-2 h-4 w-4" />
                    Cancel
                  </Button>
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

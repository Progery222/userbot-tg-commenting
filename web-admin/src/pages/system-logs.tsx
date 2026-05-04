import { useState, useMemo } from "react";
import { useApp } from "@/components/app-provider";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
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
  RefreshCw,
  Activity,
  AlertTriangle,
  Search,
} from "lucide-react";
import type { EventItem } from "@/types";

function LevelBadge({ level }: { level: string }) {
  const normalized = level.toLowerCase();
  const styles: Record<string, string> = {
    error:
      "bg-red-100 text-red-700 dark:bg-red-950/50 dark:text-red-400",
    warning:
      "bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-400",
    info:
      "bg-blue-100 text-blue-700 dark:bg-blue-950/50 dark:text-blue-400",
    success:
      "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        styles[normalized] ?? styles.info
      )}
    >
      {level}
    </span>
  );
}

export function SystemLogsPage() {
  const { data, loading, error, refresh } = useApp();
  const [filter, setFilter] = useState("");

  const events = data?.events ?? [];

  const filteredEvents = useMemo(() => {
    const term = filter.trim().toLowerCase();
    if (!term) return events;
    return events.filter(
      (e: EventItem) =>
        e.message.toLowerCase().includes(term) ||
        e.event_type.toLowerCase().includes(term)
    );
  }, [events, filter]);

  if (loading || data === null) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex items-center gap-2 text-muted-foreground">
          <Activity className="h-5 w-5 animate-spin" />
          <span className="text-sm font-medium">Loading logs...</span>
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

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">System Logs</h1>
          <p className="text-sm text-muted-foreground mt-1">
            View system events and activity logs.
          </p>
        </div>
        <Button onClick={() => refresh()}>
          <RefreshCw className="mr-2 h-4 w-4" />
          Refresh
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Events</CardTitle>
          <CardDescription>
            {filteredEvents.length} event{filteredEvents.length !== 1 ? "s" : ""}{" "}
            {filter ? "matching filter" : "total"}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="mb-4 flex items-center gap-2">
            <Search className="h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Filter by message or event type..."
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              className="max-w-sm"
            />
          </div>

          {filteredEvents.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-sm text-muted-foreground">
              {filter
                ? "No events match the current filter."
                : "No events recorded yet."}
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Timestamp</TableHead>
                  <TableHead>Event Type</TableHead>
                  <TableHead>Level</TableHead>
                  <TableHead>Message</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filteredEvents.map((event: EventItem) => (
                  <TableRow key={event.id}>
                    <TableCell className="whitespace-nowrap text-muted-foreground">
                      {new Date(event.created_at).toLocaleString()}
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline">{event.event_type}</Badge>
                    </TableCell>
                    <TableCell>
                      <LevelBadge level={event.level} />
                    </TableCell>
                    <TableCell className="max-w-md truncate">
                      {event.message}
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

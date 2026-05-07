import { Outlet, Link, useLocation } from "react-router-dom";
import { useTheme } from "@/components/theme-provider";
import { useApp } from "@/components/app-provider";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  Users,
  Globe,
  Hash,
  FileText,
  ClipboardCheck,
  ScrollText,
  GitBranch,
  Moon,
  Sun,
  RefreshCw,
  Shield,
  Languages,
} from "lucide-react";

const navItems = [
  { to: "/dashboard", icon: LayoutDashboard, key: "nav.dashboard" },
  { to: "/accounts", icon: Users, key: "nav.accounts" },
  { to: "/proxies", icon: Globe, key: "nav.proxies" },
  { to: "/targets", icon: Hash, key: "nav.targets" },
  { to: "/scenarios", icon: FileText, key: "nav.scenarios" },
  { to: "/approval-queue", icon: ClipboardCheck, key: "nav.approvalQueue" },
  { to: "/rules", icon: GitBranch, key: "nav.rules" },
  { to: "/system-logs", icon: ScrollText, key: "nav.systemLogs" },
];

export function Layout() {
  const { theme, setTheme } = useTheme();
  const { adminToken, setAdminToken, refresh, loading } = useApp();
  const { locale, setLocale, t } = useI18n();
  const location = useLocation();

  return (
    <div className="flex h-screen w-full bg-background text-foreground">
      <aside className="flex w-64 flex-col border-r border-border bg-card">
        <div className="flex items-center gap-2 px-4 py-5">
          <Shield className="h-6 w-6 text-primary" />
          <span className="text-lg font-bold tracking-tight">{t("app.title")}</span>
        </div>

        <div className="px-3 py-2">
          <label className="text-xs font-medium text-muted-foreground">
            {t("common.adminToken")}
          </label>
          <input
            type="password"
            value={adminToken}
            onChange={(e) => setAdminToken(e.target.value)}
            placeholder={t("common.adminTokenPlaceholder")}
            className="mt-1 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground outline-none focus:ring-2 focus:ring-ring"
          />
        </div>

        <nav className="flex-1 space-y-1 px-3 py-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = location.pathname === item.to;
            return (
              <Link
                key={item.to}
                to={item.to}
                className={cn(
                  "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-accent hover:text-accent-foreground"
                )}
              >
                <Icon className="h-4 w-4" />
                {t(item.key)}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-border p-3">
          <div className="flex items-center justify-between gap-2">
            <button
              onClick={() => void refresh()}
              disabled={loading}
              className="flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground disabled:opacity-50"
            >
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
              {t("common.refresh")}
            </button>

            <div className="flex items-center gap-1">
              <button
                onClick={() => setLocale(locale === "ru" ? "en" : "ru")}
                title={t("lang.switch")}
                aria-label={t("lang.switch")}
                className="flex items-center gap-1 rounded-md px-2 py-2 text-xs font-semibold uppercase text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
              >
                <Languages className="h-4 w-4" />
                {locale}
              </button>

              <button
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                className="rounded-md p-2 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
              >
                {theme === "dark" ? (
                  <Sun className="h-4 w-4" />
                ) : (
                  <Moon className="h-4 w-4" />
                )}
              </button>
            </div>
          </div>
        </div>
      </aside>

      <main className="flex-1 overflow-auto">
        <div className="mx-auto max-w-7xl p-6">
          <Outlet />
        </div>
      </main>
    </div>
  );
}

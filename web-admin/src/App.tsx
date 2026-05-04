import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { ThemeProvider } from "@/components/theme-provider";
import { AppProvider } from "@/components/app-provider";
import { Layout } from "@/components/layout/layout";
import { DashboardPage } from "@/pages/dashboard";
import { AccountsPage } from "@/pages/accounts";
import { ProxiesPage } from "@/pages/proxies";
import { ScenariosPage } from "@/pages/scenarios";
import { ApprovalQueuePage } from "@/pages/approval-queue";
import { SystemLogsPage } from "@/pages/system-logs";

export function App() {
  return (
    <ThemeProvider defaultTheme="dark" storageKey="userbot-theme">
      <AppProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/accounts" element={<AccountsPage />} />
              <Route path="/proxies" element={<ProxiesPage />} />
              <Route path="/scenarios" element={<ScenariosPage />} />
              <Route path="/approval-queue" element={<ApprovalQueuePage />} />
              <Route path="/system-logs" element={<SystemLogsPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AppProvider>
    </ThemeProvider>
  );
}

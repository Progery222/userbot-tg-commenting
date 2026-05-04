import { createContext, useContext, useState, useCallback } from "react";
import type { AppData } from "@/lib/api";
import { loadAllData } from "@/lib/api";

interface AppState {
  data: AppData | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  adminToken: string;
  setAdminToken: (token: string) => void;
}

const AppContext = createContext<AppState | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [adminToken, setAdminTokenState] = useState(
    () => localStorage.getItem("adminToken") ?? ""
  );
  const [data, setData] = useState<AppData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const setAdminToken = useCallback((token: string) => {
    localStorage.setItem("adminToken", token);
    setAdminTokenState(token);
  }, []);

  const refresh = useCallback(async () => {
    if (!adminToken) return;
    setLoading(true);
    setError(null);
    try {
      const result = await loadAllData();
      setData(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, [adminToken]);

  return (
    <AppContext.Provider
      value={{ data, loading, error, refresh, adminToken, setAdminToken }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error("useApp must be used within an AppProvider");
  }
  return context;
}

import { useCallback, useEffect, useState } from "react";
import StudioShell from "./StudioShell";
import WelcomePage from "./WelcomePage";

interface HealthResponse {
  status: string;
  service: string;
  environment: string;
  database: string;
}

interface FlagsmithConfigStatus {
  management: {
    configured: boolean;
    base_url: string;
    default_project_id: number | null;
    default_environment_id: string | null;
  };
  edge: {
    configured: boolean;
    base_url: string;
  };
}

interface SmokeTestReport {
  mode: string;
  management: {
    configured: boolean;
    connected: boolean;
    status: string;
    project_count: number | null;
    selected_project: { id: number; name: string } | null;
    environments: Array<{ id: string; name: string }>;
    error: string | null;
  };
  edge: {
    configured: boolean;
    connected: boolean;
    status: string;
    flag_count: number | null;
    error: string | null;
  };
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";

export default function App() {
  const [entered, setEntered] = useState(false);
  const [activeNav, setActiveNav] = useState("Overview");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [fsStatus, setFsStatus] = useState<FlagsmithConfigStatus | null>(null);
  const [smokeReport, setSmokeReport] = useState<SmokeTestReport | null>(null);
  const [smokeLoading, setSmokeLoading] = useState(false);
  const [smokeError, setSmokeError] = useState<string | null>(null);

  const fetchHealthAndConfig = useCallback(async () => {
    setHealthLoading(true);
    setHealthError(null);
    try {
      const [healthResp, fsResp] = await Promise.all([
        fetch(`${API_BASE_URL}/api/health`),
        fetch(`${API_BASE_URL}/api/flagsmith/status`),
      ]);
      if (!healthResp.ok) throw new Error(`HTTP ${healthResp.status}`);
      setHealth((await healthResp.json()) as HealthResponse);
      if (fsResp.ok) setFsStatus((await fsResp.json()) as FlagsmithConfigStatus);
      else setFsStatus(null);
    } catch (err) {
      setHealth(null);
      setFsStatus(null);
      setHealthError(err instanceof Error ? err.message : "Failed to reach backend");
    } finally {
      setHealthLoading(false);
    }
  }, []);

  const runLiveSmokeTest = useCallback(async () => {
    setSmokeLoading(true);
    setSmokeError(null);
    try {
      const resp = await fetch(`${API_BASE_URL}/api/flagsmith/smoke-test`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      setSmokeReport((await resp.json()) as SmokeTestReport);
    } catch (err) {
      setSmokeReport(null);
      setSmokeError(err instanceof Error ? err.message : "Connectivity test failed");
    } finally {
      setSmokeLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchHealthAndConfig();
  }, [fetchHealthAndConfig]);

  if (!entered) {
    return <WelcomePage onEnter={() => setEntered(true)} />;
  }

  return (
    <StudioShell
      activeNav={activeNav}
      setActiveNav={setActiveNav}
      health={health}
      healthError={healthError ?? ""}
      healthLoading={healthLoading}
      fsStatus={fsStatus}
      smokeReport={smokeReport}
      smokeLoading={smokeLoading}
      smokeError={smokeError}
      fetchHealthAndConfig={() => void fetchHealthAndConfig()}
      runLiveSmokeTest={() => void runLiveSmokeTest()}
    />
  );
}

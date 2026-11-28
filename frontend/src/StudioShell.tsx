import "./ExperaStudio.css";
import Experiments from "./components/Experiments";
import Investigations from "./components/Investigations";
import Proposals from "./components/Proposals";
import Reports from "./components/Reports";

type Health = {
  status: string;
  service: string;
  environment: string;
  database: string;
};

type FlagsmithStatus = {
  management: {
    configured: boolean;
    base_url?: string;
    default_project_id: number | null;
    default_environment_id: string | null;
  };
  edge: {
    configured: boolean;
    base_url?: string;
  };
};

type SmokeReport = {
  mode: string;
  management: {
    configured: boolean;
    connected: boolean;
    status?: string;
    project_count: number | null;
    selected_project: { id: number; name: string } | null;
    environments: Array<{ id: string; name: string }>;
    error?: string | null;
  };
  edge: {
    configured: boolean;
    connected: boolean;
    status?: string;
    flag_count: number | null;
    error?: string | null;
  };
};

type Props = {
  activeNav: string;
  setActiveNav: (value: string) => void;
  health: Health | null;
  healthError: string;
  healthLoading: boolean;
  fsStatus: FlagsmithStatus | null;
  smokeReport: SmokeReport | null;
  smokeLoading: boolean;
  smokeError: string | null;
  fetchHealthAndConfig: () => void;
  runLiveSmokeTest: () => void;
};

const destinations = [
  { label: "Experiments", number: "01", caption: "Plan your next test", symbol: "flask", color: "peach" },
  { label: "Investigations", number: "02", caption: "Find the signals", symbol: "search", color: "sage" },
  { label: "Proposals", number: "03", caption: "Decide what to improve", symbol: "layers", color: "olive" },
  { label: "Reports", number: "04", caption: "See what you learned", symbol: "chart", color: "cream" },
];

function DestinationIcon({ name }: { name: string }) {
  const paths: Record<string, React.ReactNode> = {
    flask: <><path d="M9 3h6"/><path d="M10 3v7l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3"/><path d="M7 16h10"/></>,
    search: <><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></>,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5"/><path d="m3 16 9 5 9-5"/></>,
    chart: <><path d="M4 19V5"/><path d="M4 19h17"/><path d="m7 15 4-4 3 2 5-6"/></>,
  };
  return (
    <svg viewBox="0 0 24 24" width="26" height="26" fill="none"
      stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true">
      {paths[name] ?? paths.flask}
    </svg>
  );
}
export default function StudioShell(props: Props) {
  const {
    activeNav, setActiveNav, health, healthError, healthLoading,
    fsStatus, smokeReport, smokeLoading, smokeError,
    fetchHealthAndConfig, runLiveSmokeTest
  } = props;

  const selected = destinations.find(item => item.label === activeNav);

  return (
    <main className="studio">
      {/* Branding header removed for a cleaner studio layout */}
      <header className="studio-header" style={{ display: "none" }}>
        <button className="studio-brand" onClick={() => setActiveNav("Overview")} aria-label="EXPERA home">
          <span className="studio-monogram">e.</span>
          <span className="studio-wordmark">EXPERA</span>
        </button>
        <div className="studio-header-note">
          <span className="studio-pulse" />
          A LITTLE LAB FOR BIG IDEAS
        </div>
      </header>

      {activeNav === "Overview" ? (
        <>
          <section className="studio-hero">
            <div className="studio-hero-copy">
              <div className="studio-eyebrow">WELCOME TO YOUR EXPERIMENT STUDIO</div>
              <h1 className="studio-headline">
                Let's make<br />
                something <em>meaningful.</em>
              </h1>
              <p className="studio-intro">
                Plan with intention, follow the evidence and turn
                your experiments into something worth learning from.
              </p>
              <button className="studio-hero-button" onClick={() => setActiveNav("Experiments")}>
                Start an experiment 
              </button>
            </div>

            <div className="studio-hero-art" aria-label="Experiment illustration">
              <div className="studio-art-circle">
                <svg viewBox="0 0 220 240" role="img" aria-label="A simple laboratory flask">
                  <path d="M82 28 L138 28 M95 28 L95 85 L55 156 Q43 181 69 193 L151 193 Q177 181 165 156 L125 85 L125 28"
                    fill="none" stroke="#414C3D" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round"/>
                  <path d="M75 135 L145 135 L163 165 Q175 186 151 190 L69 190 Q45 186 57 165 Z"
                    fill="#F19B86"/>
                  <path d="M75 135 L145 135" stroke="#414C3D" strokeWidth="3" strokeLinecap="round"/>
                  <circle cx="90" cy="158" r="6" fill="#F7F3EE"/>
                  <circle cx="119" cy="174" r="5" fill="#F7F3EE"/>
                  <circle cx="135" cy="151" r="4" fill="#F7F3EE"/>
                  <path d="M99 76 L121 76" stroke="#414C3D" strokeWidth="3" strokeLinecap="round"/>
                </svg>
              </div>
              <span className="studio-art-spark spark-a" aria-hidden="true"><svg viewBox="0 0 24 24" width="20" height="20"><path d="M12 2 14.5 9.5 22 12 14.5 14.5 12 22 9.5 14.5 2 12 9.5 9.5Z" fill="#414C3D"/></svg></span>
              <span className="studio-art-spark spark-b" aria-hidden="true"><svg viewBox="0 0 24 24" width="15" height="15"><path d="M12 2 14.5 9.5 22 12 14.5 14.5 12 22 9.5 14.5 2 12 9.5 9.5Z" fill="#F19B86"/></svg></span>
              
            </div>
          </section>

          <section className="studio-destinations">
            <div className="studio-destination-heading">
              <h2>Your little corner of discovery</h2>
              <span>01 — 04</span>
            </div>
            <div className="studio-destination-list">
              {destinations.map(item => (
                <button
                  key={item.label}
                  className={`studio-destination destination-${item.color}`}
                  onClick={() => setActiveNav(item.label)}
                >
                  <span className="destination-number">{item.number}</span>
                  <span className="destination-symbol"><DestinationIcon name={item.symbol} /></span>
                  <span className="destination-copy">
                    <strong>{item.label}</strong>
                    <small>{item.caption}</small>
                  </span>
                  
                </button>
              ))}
            </div>
          </section>

          <section className="studio-status">
            <div className="studio-status-heading">
              <div>
                <span className="studio-eyebrow">BEHIND THE SCENES</span>
                <h2>Everything ticking along?</h2>
              </div>
              <button className="studio-small-button" onClick={fetchHealthAndConfig} disabled={healthLoading}>
                {healthLoading ? "Checking…" : "Refresh"}
              </button>
            </div>

            <div className="studio-status-list">
              <div className="studio-status-row">
                <span>Backend</span>
                <strong className={health?.status === "ok" ? "status-good" : ""}>
                  {healthLoading ? "Checking…" : health?.status ?? "Unavailable"}
                </strong>
              </div>
              <div className="studio-status-row">
                <span>Database</span>
                <strong>{health?.database ?? "—"}</strong>
              </div>
              <div className="studio-status-row">
                <span>Flagsmith Management API</span>
                <strong>{fsStatus?.management?.configured ? "Configured" : "Not configured"}</strong>
              </div>
              <div className="studio-status-row">
                <span>Flagsmith Edge API</span>
                <strong>{fsStatus?.edge?.configured ? "Configured" : "Not configured"}</strong>
              </div>
            </div>

            {healthError && <p className="studio-error">{healthError}</p>}

            <button className="studio-test-button" onClick={runLiveSmokeTest} disabled={smokeLoading}>
              {smokeLoading ? "Testing connection…" : "Test Flagsmith connection"}
            </button>

            {smokeError && <p className="studio-error">{smokeError}</p>}

            {smokeReport && (
              <div className="studio-smoke">
                <span>CONNECTION TEST · {smokeReport.mode}</span>
                <p>Management API: {smokeReport.management.connected ? "Connected" : "Not connected"}</p>
                <p>Edge API: {smokeReport.edge.connected ? "Connected" : "Not connected"}</p>
                {smokeReport.management.error && <p>{smokeReport.management.error}</p>}
                {smokeReport.edge.error && <p>{smokeReport.edge.error}</p>}
              </div>
            )}
          </section>
        </>
      ) : activeNav === "Experiments" ? (
        <section className="studio-workspace">
          <button className="studio-back" onClick={() => setActiveNav("Overview")}>? Back to home</button>
          <div className="studio-eyebrow">01 — EXPERIMENT DESIGN</div>
          <h1 className="studio-workspace-title">A good question<br /><em>is a great start.</em></h1>
          <Experiments />
        </section>
      ) : activeNav === "Investigations" ? (
        <section className="studio-workspace">
          <button className="studio-back" onClick={() => setActiveNav("Overview")}>? Back to home</button>
          <div className="studio-eyebrow">02 — EXPERIMENT INTEGRITY</div>
          <h1 className="studio-workspace-title">Follow the evidence<br /><em>find the signals.</em></h1>
          <Investigations />
        </section>
      ) : activeNav === "Proposals" ? (
        <section className="studio-workspace">
          <button className="studio-back" onClick={() => setActiveNav("Overview")}>Back to home</button>
          <div className="studio-eyebrow">03 — HUMAN REVIEW</div>
          <h1 className="studio-workspace-title">Decide what<br /><em>to improve.</em></h1>
          <Proposals />
        </section>
      ) : activeNav === "Reports" ? (
        <section className="studio-workspace">
          <button className="studio-back" onClick={() => setActiveNav("Overview")}>Back to home</button>
          <div className="studio-eyebrow">04 — INTEGRITY REPORTS</div>
          <h1 className="studio-workspace-title">See what you learned<br /><em>make it measurable.</em></h1>
          <Reports />
        </section>) : (
        <section className="studio-workspace">
          <button className="studio-back" onClick={() => setActiveNav("Overview")}>? Back to home</button>
          <div className="studio-eyebrow">{selected?.number} — YOUR WORKSPACE</div>
          <h1 className="studio-workspace-title">{selected?.label}<br /><em>{selected?.caption}.</em></h1>
          <div className="studio-coming-soon">
            <span className="coming-soon-symbol" aria-hidden="true">{selected?.symbol}</span>
            <h2>We're making this space.</h2>
            <p>This part of the lab is on its way. Its workflow and backend are already taking shape.</p>
          </div>
        </section>
      )}

      <footer className="studio-footer">
        <span>EXPERA · EXPERIMENT INTEGRITY</span>
        <span>PLAN WITH CARE. VERIFY WITH EVIDENCE.</span>
      </footer>
    </main>
  );
}














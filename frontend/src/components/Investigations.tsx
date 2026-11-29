import "./Investigations.css";
import { useEffect, useState } from "react";
import { get, post } from "../api";

type Contract = {
  contract_id: string;
  experiment_name?: string;
  description?: string;
  lifecycle_state?: string;
  flagsmith_binding?: {
    project_id?: number;
    environment_id?: string;
    feature_name?: string;
  };
};

type ContractItem = {
  contract: Contract;
  latest_validation?: unknown;
};

type Evidence = {
  id: string;
  source: string;
  check_name: string;
  observed_at?: string;
  description?: string;
  observed_value?: unknown;
  reference?: string;
};

type Finding = {
  id: string;
  check_name: string;
  status: string;
  severity: string;
  title: string;
  explanation: string;
  expected?: unknown;
  observed?: unknown;
  evidence_ids?: string[];
  recommendation?: string;
};

type Report = {
  id: string;
  contract_id: string;
  contract_version: number;
  readiness: string;
  started_at?: string;
  completed_at?: string;
  findings: Finding[];
  evidence: Evidence[];
  summary?: string;
  unverified_checks?: string[];
  errors?: string[];
};

type HistoryItem = Report;

const readinessClass = (value?: string) =>
  (value || "incomplete").toLowerCase().replace(/[^a-z0-9-]/g, "");

function Investigations() {
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [selectedContract, setSelectedContract] = useState("");
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [selectedEvidence, setSelectedEvidence] = useState<Evidence | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    loadContracts();
  }, []);

  async function loadContracts() {
    setError("");
    try {
      const result = await get<ContractItem[]>("/api/contracts");
      const mapped = Array.isArray(result)
        ? result.map((item) => item.contract).filter(Boolean)
        : [];
      setContracts(mapped);
      if (mapped.length > 0) setSelectedContract(mapped[0].contract_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load contracts.");
    }
  }

  useEffect(() => {
    if (selectedContract) loadHistory(selectedContract);
  }, [selectedContract]);

  async function loadHistory(contractId: string) {
    setLoadingHistory(true);
    setHistory([]);
    setReport(null);
    setSelectedEvidence(null);
    try {
      const result = await get<HistoryItem[]>(
        `/api/contracts/${contractId}/investigations`
      );
      setHistory(Array.isArray(result) ? result : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load investigation history.");
    } finally {
      setLoadingHistory(false);
    }
  }

  async function runInvestigation() {
    if (!selectedContract) return;
    setLoading(true);
    setError("");
    setReport(null);
    setSelectedEvidence(null);
    try {
      const result = await post<Report>(
        `/api/contracts/${selectedContract}/investigate`
      );
      setReport(result);
      await loadHistory(selectedContract);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Investigation failed.");
    } finally {
      setLoading(false);
    }
  }

  async function openReport(reportId: string) {
    if (!selectedContract) return;
    setError("");
    setSelectedEvidence(null);
    try {
      const result = await get<Report>(
        `/api/contracts/${selectedContract}/investigations/${reportId}`
      );
      setReport(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to open report.");
    }
  }

  const visibleFindings = report?.findings?.filter((finding) =>
    filter === "all" ? true : finding.severity.toLowerCase() === filter
  ) || [];

  const evidenceById = new Map(
    (report?.evidence || []).map((item) => [item.id, item])
  );

  return (
    <div className="investigations-page">
      <div className="investigation-intro">
        <div className="investigation-eyebrow">EVIDENCE · INSPECTION · INTEGRITY</div>
        <h2>Investigate the <em>signals.</em></h2>
        <p>
          Inspect experiment integrity, uncover configuration inconsistencies,
          and trace every finding back to its evidence.
        </p>
      </div>

      <section className="investigation-launch">
        <div className="investigation-launch-top">
          <div>
            <span className="investigation-label">CONTRACT</span>
            <h3>Choose an experiment</h3>
          </div>
          <span className="investigation-count">
            {contracts.length} available
          </span>
        </div>

        <select
          value={selectedContract}
          onChange={(e) => setSelectedContract(e.target.value)}
          disabled={contracts.length === 0 || loading}
          className="investigation-select"
        >
          {contracts.length === 0 && (
            <option value="">No contracts available</option>
          )}
          {contracts.map((contract) => (
            <option key={contract.contract_id} value={contract.contract_id}>
              {contract.experiment_name || contract.contract_id}
            </option>
          ))}
        </select>

        {selectedContract && (
          <div className="investigation-binding">
            <div className="investigation-binding-item">
              <span className="investigation-binding-label">FLAG</span>
              <span className="investigation-binding-value">
                {contracts.find((c) => c.contract_id === selectedContract)
                  ?.flagsmith_binding?.feature_name || "Not specified"}
              </span>
            </div>
            <div className="investigation-binding-item">
              <span className="investigation-binding-label">ENVIRONMENT</span>
              <span className="investigation-binding-value">
                Development
              </span>
            </div>
          </div>
        )}

        <button
          className="investigation-run"
          onClick={runInvestigation}
          disabled={!selectedContract || loading}
        >
          {loading ? "Investigating..." : "Run Investigation"}
        </button>
        <div className="investigation-safety-note">
          Investigation is strictly read-only. Every finding is supported by verifiable evidence, with no changes made to live flag configurations.
        </div>
      </section>

      {error && (
        <div className="investigation-error">
          <strong>Something went wrong</strong>
          <span>{error}</span>
        </div>
      )}

      {report && (
        <section className="investigation-report">
          <div className="investigation-report-header">
            <div>
              <span className="investigation-label">LATEST INSPECTION</span>
              <h3>Investigation results</h3>
            </div>
            <span className={`investigation-readiness ${readinessClass(report.readiness)}`}>
              {report.readiness?.replace(/_/g, " ") || "Unknown"}
            </span>
          </div>

          <div className="investigation-summary">
            {report.summary || "Investigation completed. Review the findings below."}
          </div>

          <div className="investigation-stats">
            <div>
              <strong>{report.findings?.length || 0}</strong>
              <span>Findings</span>
            </div>
            <div>
              <strong>{report.evidence?.length || 0}</strong>
              <span>Evidence records</span>
            </div>
            <div>
              <strong>{report.unverified_checks?.length || 0}</strong>
              <span>Unverified checks</span>
            </div>
          </div>

          {report.errors && report.errors.length > 0 && (
            <div className="investigation-errors">
              <h4>Inspection notes</h4>
              {report.errors.map((item, index) => (
                <p key={index}>{item}</p>
              ))}
            </div>
          )}

          {report.unverified_checks && report.unverified_checks.length > 0 && (
            <div className="investigation-unverified">
              <h4>Checks requiring further verification</h4>
              {report.unverified_checks.map((item, index) => (
                <div key={index}>{item}</div>
              ))}
            </div>
          )}

          <div className="investigation-findings-header">
            <h4>Findings</h4>
            <select
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              className="investigation-filter"
            >
              <option value="all">All severities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
              <option value="info">Info</option>
            </select>
          </div>

          {visibleFindings.length === 0 ? (
            <div className="investigation-empty">
              No findings for this filter.
            </div>
          ) : (
            <div className="investigation-findings">
              {visibleFindings.map((finding) => (
                <article key={finding.id} className="investigation-finding">
                  <div className="finding-topline">
                    <span className={`finding-severity ${readinessClass(finding.severity)}`}>
                      {finding.severity}
                    </span>
                    <span className={`finding-status ${readinessClass(finding.status)}`}>
                      {finding.status}
                    </span>
                  </div>
                  <h5>{finding.title}</h5>
                  <p>{finding.explanation}</p>

                  {(finding.expected !== undefined || finding.observed !== undefined) && (
                    <div className="finding-comparison">
                      {finding.expected !== undefined && (
                        <div>
                          <span>EXPECTED</span>
                          <pre>{JSON.stringify(finding.expected, null, 2)}</pre>
                        </div>
                      )}
                      {finding.observed !== undefined && (
                        <div>
                          <span>OBSERVED</span>
                          <pre>{JSON.stringify(finding.observed, null, 2)}</pre>
                        </div>
                      )}
                    </div>
                  )}

                  {finding.recommendation && (
                    <div className="finding-recommendation">
                      <span>RECOMMENDATION</span>
                      <p>{finding.recommendation}</p>
                    </div>
                  )}

                  {finding.evidence_ids && finding.evidence_ids.length > 0 && (
                    <div className="finding-evidence-links">
                      <span>LINKED EVIDENCE</span>
                      {finding.evidence_ids.map((id) => {
                        const item = evidenceById.get(id);
                        return (
                          <button
                            key={id}
                            onClick={() => item && setSelectedEvidence(item)}
                            disabled={!item}
                          >
                            {item?.check_name || id}
                            ?
                          </button>
                        );
                      })}
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}

          <div className="investigation-evidence-section">
            <h4>Evidence ledger</h4>
            {report.evidence?.length ? (
              <div className="investigation-evidence-grid">
                {report.evidence.map((item) => (
                  <button
                    className="evidence-card"
                    key={item.id}
                    onClick={() => setSelectedEvidence(item)}
                  >
                    <span className="evidence-source">{item.source.replace(/_/g, " ")}</span>
                    <strong>{item.check_name}</strong>
                    <p>{item.description}</p>
                    <span className="evidence-open">Inspect record</span>
                  </button>
                ))}
              </div>
            ) : (
              <div className="investigation-empty">
                No evidence records returned.
              </div>
            )}
          </div>

          {selectedEvidence && (
            <div className="evidence-detail">
              <div className="evidence-detail-header">
                <h4>Evidence record</h4>
                <button onClick={() => setSelectedEvidence(null)}>Close Ã—</button>
              </div>
              <div className="evidence-detail-body">
                <div>
                  <span>CHECK</span>
                  <strong>{selectedEvidence.check_name}</strong>
                </div>
                <div>
                  <span>SOURCE</span>
                  <strong>{selectedEvidence.source.replace(/_/g, " ")}</strong>
                </div>
                <div>
                  <span>DESCRIPTION</span>
                  <p>{selectedEvidence.description || "No description supplied."}</p>
                </div>
                <div>
                  <span>OBSERVED VALUE</span>
                  <pre>{JSON.stringify(selectedEvidence.observed_value, null, 2) ?? "Not recorded"}</pre>
                </div>
                {selectedEvidence.reference && (
                  <div>
                    <span>REFERENCE</span>
                    <p>{selectedEvidence.reference}</p>
                  </div>
                )}
                <div>
                  <span>RECORD ID</span>
                  <code>{selectedEvidence.id}</code>
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      <section className="investigation-history">
        <div className="investigation-history-header">
          <div>
            <span className="investigation-label">ARCHIVE</span>
            <h3>Investigation history</h3>
          </div>
          <span>{history.length} records</span>
        </div>

        {loadingHistory ? (
          <div className="investigation-empty">Loading history...</div>
        ) : history.length === 0 ? (
          <div className="investigation-empty">
            No investigations recorded for this contract yet.
          </div>
        ) : (
          <div className="investigation-history-list">
            {history.map((item) => (
              <button
                key={item.id}
                className={`investigation-history-item ${report?.id === item.id ? "selected" : ""}`}
                onClick={() => openReport(item.id)}
              >
                <div className="history-item-main">
                  <strong>{item.summary || "Investigation report"}</strong>
                  <span>{item.started_at ? new Date(item.started_at).toLocaleString() : item.id}</span>
                </div>
                <div className="history-item-meta">
                  <span className={`investigation-readiness ${readinessClass(item.readiness)}`}>
                    {item.readiness?.replace(/_/g, " ") || "Unknown"}
                  </span>
                  <span>{item.findings?.length || 0} findings</span>
                </div>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export default Investigations;

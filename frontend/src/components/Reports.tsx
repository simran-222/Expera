import "./Reports.css";
import { useEffect, useMemo, useState } from "react";
import { get } from "../api";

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

type Evidence = {
  id: string;
  source: string;
  check_name: string;
  observed_at?: string;
  description?: string;
  observed_value?: unknown;
  reference?: string;
};

type Investigation = {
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

type Proposal = {
  id: string;
  investigation_id: string;
  status: string;
  title: string;
  proposal_type: string;
  finding_id: string;
  risk: string;
};

const statuses = ["pass", "fail", "review", "unverified"];
const severities = ["critical", "high", "medium", "low", "info"];

function formatDate(value?: string) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function displayValue(value: unknown) {
  if (value === undefined || value === null) return "Not recorded";
  if (typeof value === "string") return value;
  return JSON.stringify(value, null, 2);
}

function safeLabel(value?: string) {
  if (!value) return "Unknown";
  return value.replace(/_/g, " ");
}

export default function Reports() {
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [report, setReport] = useState<Investigation | null>(null);
  const [proposals, setProposals] = useState<Proposal[]>([]);

  const [selectedContract, setSelectedContract] = useState("");
  const [selectedInvestigation, setSelectedInvestigation] = useState("");

  const [loadingContracts, setLoadingContracts] = useState(true);
  const [loadingInvestigations, setLoadingInvestigations] = useState(false);
  const [loadingReport, setLoadingReport] = useState(false);
  const [loadingProposals, setLoadingProposals] = useState(false);

  const [error, setError] = useState("");

  useEffect(() => {
    async function loadContracts() {
      try {
        setLoadingContracts(true);
        setError("");

        const result = await get<ContractItem[]>("/api/contracts");
        const available = result.map((item) => item.contract);

        setContracts(available);
        if (available.length) setSelectedContract(available[0].contract_id);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load contracts.");
      } finally {
        setLoadingContracts(false);
      }
    }

    void loadContracts();
  }, []);

  useEffect(() => {
    if (!selectedContract) {
      setInvestigations([]);
      setSelectedInvestigation("");
      setReport(null);
      setProposals([]);
      return;
    }

    async function loadHistory() {
      try {
        setLoadingInvestigations(true);
        setError("");
        setInvestigations([]);
        setSelectedInvestigation("");
        setReport(null);
        setProposals([]);

        const result = await get<Investigation[]>(
          `/api/contracts/${encodeURIComponent(selectedContract)}/investigations`,
        );

        setInvestigations(result);
        if (result.length) setSelectedInvestigation(result[0].id);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load investigation history.");
      } finally {
        setLoadingInvestigations(false);
      }
    }

    void loadHistory();
  }, [selectedContract]);

  useEffect(() => {
    if (!selectedContract || !selectedInvestigation) {
      setReport(null);
      setProposals([]);
      return;
    }

    async function loadReport() {
      try {
        setLoadingReport(true);
        setLoadingProposals(true);
        setError("");
        setReport(null);
        setProposals([]);

        const [savedReport, savedProposals] = await Promise.all([
          get<Investigation>(
            `/api/contracts/${encodeURIComponent(selectedContract)}/investigations/${encodeURIComponent(selectedInvestigation)}`,
          ),
          get<Proposal[]>(
            `/api/proposals/investigation/${encodeURIComponent(selectedInvestigation)}`,
          ),
        ]);

        setReport(savedReport);
        setProposals(savedProposals);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load report.");
      } finally {
        setLoadingReport(false);
        setLoadingProposals(false);
      }
    }

    void loadReport();
  }, [selectedContract, selectedInvestigation]);

  const counts = useMemo(() => {
    const findings = report?.findings ?? [];
    const evidence = report?.evidence ?? [];

    const statusCounts = Object.fromEntries(
      statuses.map((status) => [
        status,
        findings.filter((finding) => finding.status === status).length,
      ]),
    ) as Record<string, number>;

    const severityCounts = Object.fromEntries(
      severities.map((severity) => [
        severity,
        findings.filter((finding) => finding.severity === severity).length,
      ]),
    ) as Record<string, number>;

    const evidenceLinked = findings.filter(
      (finding) => (finding.evidence_ids ?? []).length > 0,
    ).length;

    const proposalCounts = Object.fromEntries(
      ["proposed", "accepted", "rejected", "resolved"].map((status) => [
        status,
        proposals.filter((proposal) => proposal.status === status).length,
      ]),
    ) as Record<string, number>;

    return {
      total: findings.length,
      evidenceTotal: evidence.length,
      statusCounts,
      severityCounts,
      evidenceLinked,
      evidenceCoverage: findings.length
        ? Math.round((evidenceLinked / findings.length) * 100)
        : 0,
      proposalCounts,
    };
  }, [report, proposals]);

  const selectedContractDetails = contracts.find(
    (contract) => contract.contract_id === selectedContract,
  );

  const findings = report?.findings ?? [];
  const evidence = report?.evidence ?? [];

  function handlePrint() {
    window.print();
  }

  return (
    <main className="reports-page">
      <header className="reports-intro">
        <div className="reports-eyebrow">04 / INTEGRITY REPORTS</div>
        <h1>
          What did we <em>learn?</em>
        </h1>
        <p>
          A consolidated account of experiment integrity, investigation
          evidence, unresolved signals and corrective decisions.
        </p>
      </header>

      {error && (
        <div className="reports-message reports-error" role="alert">
          {error}
        </div>
      )}

      <section className="reports-selector">
        <div className="reports-section-heading">
          <span>01</span>
          <div>
            <h2>Choose a saved investigation</h2>
            <p>Reports are generated from persisted investigation records.</p>
          </div>
        </div>

        <div className="reports-select-grid">
          <label>
            <span>Experiment contract</span>
            <select
              value={selectedContract}
              onChange={(event) => setSelectedContract(event.target.value)}
              disabled={loadingContracts || contracts.length === 0}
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
          </label>

          <label>
            <span>Investigation</span>
            <select
              value={selectedInvestigation}
              onChange={(event) => setSelectedInvestigation(event.target.value)}
              disabled={loadingInvestigations || investigations.length === 0}
            >
              {investigations.length === 0 && (
                <option value="">No investigations available</option>
              )}
              {investigations.map((item) => (
                <option key={item.id} value={item.id}>
                  {formatDate(item.started_at)} · {safeLabel(item.readiness)}
                </option>
              ))}
            </select>
          </label>
        </div>

        {selectedContractDetails && (
          <div className="reports-contract-context">
            <span>SELECTED EXPERIMENT</span>
            <strong>
              {selectedContractDetails.experiment_name ||
                selectedContractDetails.contract_id}
            </strong>
            {selectedContractDetails.description && (
              <p>{selectedContractDetails.description}</p>
            )}
            {selectedContractDetails.flagsmith_binding && (
              <div className="reports-binding">
                <span>Feature</span>
                <code>
                  {selectedContractDetails.flagsmith_binding.feature_name ||
                    "Not specified"}
                </code>
                <span>Project</span>
                <code>
                  {selectedContractDetails.flagsmith_binding.project_id ??
                    "Not specified"}
                </code>
              </div>
            )}
          </div>
        )}
      </section>

      {loadingContracts || loadingInvestigations || loadingReport || loadingProposals ? (
        <section className="reports-empty">
          <span className="reports-empty-mark">...</span>
          <h2>Preparing report</h2>
          <p>Loading saved investigation and proposal records.</p>
        </section>
      ) : !selectedInvestigation ? (
        <section className="reports-empty">
          <span className="reports-empty-mark">04</span>
          <h2>No saved investigation</h2>
          <p>
            Run an investigation in the Investigations workspace before creating
            a consolidated report.
          </p>
        </section>
      ) : report ? (
        <article className="reports-document">
          <header className="reports-document-header">
            <div>
              <span className="reports-document-label">
                EXPERA / EXPERIMENT INTEGRITY
              </span>
              <h2>Investigation report</h2>
              <p>
                {selectedContractDetails?.experiment_name ||
                  report.contract_id}
              </p>
            </div>
            <button
              className="reports-print-button"
              onClick={handlePrint}
            >
              Print / Save PDF
            </button>
          </header>

          <section className="reports-verdict">
            <div>
              <span>INVESTIGATION READINESS</span>
              <strong className={`reports-readiness readiness-${report.readiness}`}>
                {safeLabel(report.readiness)}
              </strong>
            </div>
            <div className="reports-verdict-meta">
              <p>Contract version {report.contract_version}</p>
              <p>Started {formatDate(report.started_at)}</p>
              <p>Completed {formatDate(report.completed_at)}</p>
            </div>
          </section>

          <section className="reports-summary">
            <span className="reports-section-kicker">EXECUTIVE SUMMARY</span>
            <p>
              {report.summary ||
                "No executive summary was recorded for this investigation."}
            </p>
          </section>

          <section className="reports-metrics">
            <div className="reports-metric">
              <span>TOTAL FINDINGS</span>
              <strong>{counts.total}</strong>
            </div>
            <div className="reports-metric metric-pass">
              <span>PASSED</span>
              <strong>{counts.statusCounts.pass}</strong>
            </div>
            <div className="reports-metric metric-fail">
              <span>FAILED</span>
              <strong>{counts.statusCounts.fail}</strong>
            </div>
            <div className="reports-metric metric-review">
              <span>REVIEW</span>
              <strong>{counts.statusCounts.review}</strong>
            </div>
            <div className="reports-metric metric-unverified">
              <span>UNVERIFIED</span>
              <strong>{counts.statusCounts.unverified}</strong>
            </div>
          </section>

          <section className="reports-section">
            <div className="reports-section-heading">
              <span>02</span>
              <div>
                <h2>Integrity breakdown</h2>
                <p>Findings grouped by severity.</p>
              </div>
            </div>

            <div className="reports-severity-grid">
              {severities.map((severity) => (
                <div
                  key={severity}
                  className={`reports-severity severity-${severity}`}
                >
                  <span>{safeLabel(severity)}</span>
                  <strong>{counts.severityCounts[severity]}</strong>
                </div>
              ))}
            </div>

            <div className="reports-status-breakdown">
              {statuses.map((status) => {
                const count = counts.statusCounts[status];
                const percent = counts.total
                  ? (count / counts.total) * 100
                  : 0;

                return (
                  <div className="reports-status-row" key={status}>
                    <span>{safeLabel(status)}</span>
                    <div className="reports-bar-track">
                      <div
                        className={`reports-bar bar-${status}`}
                        style={{ width: `${percent}%` }}
                      />
                    </div>
                    <strong>{count}</strong>
                  </div>
                );
              })}
            </div>
          </section>

          <section className="reports-section">
            <div className="reports-section-heading">
              <span>03</span>
              <div>
                <h2>Findings & evidence</h2>
                <p>
                  Each finding is traceable to its supporting evidence records.
                </p>
              </div>
            </div>

            <div className="reports-evidence-coverage">
              <div>
                <span>FINDINGS WITH EVIDENCE REFERENCES</span>
                <strong>
                  {counts.evidenceLinked} / {counts.total}
                </strong>
              </div>
              <div>
                <span>EVIDENCE RECORDS</span>
                <strong>{counts.evidenceTotal}</strong>
              </div>
              <div>
                <span>COVERAGE</span>
                <strong>{counts.evidenceCoverage}%</strong>
              </div>
            </div>

            {findings.length === 0 ? (
              <div className="reports-empty-inline">
                No findings were recorded.
              </div>
            ) : (
              <div className="reports-findings">
                {findings.map((finding, index) => {
                  const linkedEvidence = evidence.filter((record) =>
                    (finding.evidence_ids ?? []).includes(record.id),
                  );

                  return (
                    <details className="reports-finding" key={finding.id}>
                      <summary>
                        <span className="reports-finding-number">
                          {String(index + 1).padStart(2, "0")}
                        </span>
                        <span className="reports-finding-title">
                          <strong>{finding.title}</strong>
                          <small>{finding.check_name}</small>
                        </span>
                        <span
                          className={`reports-tag tag-${finding.status}`}
                        >
                          {safeLabel(finding.status)}
                        </span>
                        <span
                          className={`reports-tag severity-tag-${finding.severity}`}
                        >
                          {safeLabel(finding.severity)}
                        </span>
                      </summary>

                      <div className="reports-finding-content">
                        <p>{finding.explanation}</p>

                        <div className="reports-expect-observe">
                          <div>
                            <span>EXPECTED</span>
                            <pre>{displayValue(finding.expected)}</pre>
                          </div>
                          <div>
                            <span>OBSERVED</span>
                            <pre>{displayValue(finding.observed)}</pre>
                          </div>
                        </div>

                        {finding.recommendation && (
                          <div className="reports-recommendation">
                            <span>RECOMMENDATION</span>
                            <p>{finding.recommendation}</p>
                          </div>
                        )}

                        <div className="reports-linked-evidence">
                          <span>LINKED EVIDENCE ({linkedEvidence.length})</span>
                          {linkedEvidence.length === 0 ? (
                            <p>No evidence records linked to this finding.</p>
                          ) : (
                            linkedEvidence.map((record) => (
                              <div
                                className="reports-evidence-card"
                                key={record.id}
                              >
                                <div>
                                  <span>{safeLabel(record.source)}</span>
                                  <strong>{record.check_name}</strong>
                                </div>
                                <p>{record.description}</p>
                                {record.reference && (
                                  <code>{record.reference}</code>
                                )}
                                <small>
                                  Observed {formatDate(record.observed_at)}
                                </small>
                              </div>
                            ))
                          )}
                        </div>
                      </div>
                    </details>
                  );
                })}
              </div>
            )}
          </section>

          <section className="reports-section">
            <div className="reports-section-heading">
              <span>04</span>
              <div>
                <h2>Corrective proposal overview</h2>
                <p>
                  Human review records associated with this investigation.
                  Proposed actions remain external to EXPERA.
                </p>
              </div>
            </div>

            <div className="reports-proposal-metrics">
              {["proposed", "accepted", "rejected", "resolved"].map((status) => (
                <div className={`reports-proposal-count proposal-${status}`} key={status}>
                  <span>{safeLabel(status)}</span>
                  <strong>{counts.proposalCounts[status]}</strong>
                </div>
              ))}
            </div>

            {proposals.length === 0 ? (
              <div className="reports-empty-inline">
                No proposals are associated with this investigation.
              </div>
            ) : (
              <div className="reports-proposal-list">
                {proposals.map((proposal) => (
                  <div className="reports-proposal-item" key={proposal.id}>
                    <div>
                      <span>{safeLabel(proposal.proposal_type)}</span>
                      <strong>{proposal.title}</strong>
                      <small>Finding {proposal.finding_id}</small>
                    </div>
                    <span className={`reports-tag proposal-tag-${proposal.status}`}>
                      {safeLabel(proposal.status)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>

          {(report.unverified_checks?.length || report.errors?.length) ? (
            <section className="reports-section reports-uncertainty">
              <div className="reports-section-heading">
                <span>05</span>
                <div>
                  <h2>Limitations & unresolved checks</h2>
                  <p>
                    Items that could not be conclusively verified or encountered
                    errors during the investigation.
                  </p>
                </div>
              </div>

              {report.unverified_checks?.length ? (
                <div className="reports-uncertainty-block">
                  <strong>Unverified checks</strong>
                  <ul>
                    {report.unverified_checks.map((item, index) => (
                      <li key={`${item}-${index}`}>{item}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {report.errors?.length ? (
                <div className="reports-uncertainty-block">
                  <strong>Investigation errors</strong>
                  <ul>
                    {report.errors.map((item, index) => (
                      <li key={`${item}-${index}`}>{item}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </section>
          ) : null}

          <section className="reports-footer-note">
            <strong>EXPERA / INTEGRITY & REVIEW BOUNDARY</strong>
            <p>
              This report summarizes a saved investigation. Findings describe
              observed integrity signals, not guarantees of experiment outcomes.
              Proposals are advisory; acceptance is a human decision and does
              not execute corrective changes. Resolution should follow external
              work and independent verification.
            </p>
            <div className="reports-report-id">
              <span>INVESTIGATION ID</span>
              <code>{report.id}</code>
            </div>
          </section>
        </article>
      ) : null}
    </main>
  );
}

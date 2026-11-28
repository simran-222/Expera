import "./Proposals.css";
import { useEffect, useState } from "react";
import { get, patch, post } from "../api";

type Contract = {
  contract_id: string;
  experiment_name?: string;
  description?: string;
  lifecycle_state?: string;
};

type ContractItem = {
  contract: Contract;
};

type Investigation = {
  id: string;
  contract_id: string;
  readiness: string;
  started_at?: string;
  completed_at?: string;
  findings?: unknown[];
};

type ProposalStatus = "proposed" | "accepted" | "rejected" | "resolved";

type Proposal = {
  id: string;
  investigation_id: string;
  contract_id: string;
  finding_id: string;
  check_name: string;
  proposal_type: string;
  status: ProposalStatus;
  title: string;
  problem: string;
  action: string;
  rationale: string;
  verification_plan: string[];
  risk: string;
  evidence_refs: string[];
  expected?: unknown;
  observed?: unknown;
  created_at: string;
  updated_at: string;
};

type GenerationResult = {
  investigation_id: string;
  contract_id: string;
  proposals: Proposal[];
  skipped_finding_ids: string[];
};

function formatDate(value?: string) {
  if (!value) return "Not available";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString();
}

function displayValue(value: unknown) {
  if (value === undefined || value === null) return "Not recorded";

  if (typeof value === "string") return value;

  return JSON.stringify(value, null, 2);
}

export default function Proposals() {
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [proposals, setProposals] = useState<Proposal[]>([]);

  const [selectedContract, setSelectedContract] = useState("");
  const [selectedInvestigation, setSelectedInvestigation] = useState("");
  const [selectedProposal, setSelectedProposal] = useState("");

  const [skippedFindings, setSkippedFindings] = useState<string[]>([]);
  const [loadingContracts, setLoadingContracts] = useState(true);
  const [loadingInvestigations, setLoadingInvestigations] = useState(false);
  const [loadingProposals, setLoadingProposals] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [updating, setUpdating] = useState(false);

  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    async function loadContracts() {
      try {
        setLoadingContracts(true);
        setError("");

        const result = await get<ContractItem[]>("/api/contracts");
        const available = result.map((item) => item.contract);

        setContracts(available);

        if (available.length > 0) {
          setSelectedContract(available[0].contract_id);
        }
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Could not load contracts.",
        );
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
      setProposals([]);
      setSelectedProposal("");
      return;
    }

    async function loadInvestigations() {
      try {
        setLoadingInvestigations(true);
        setError("");
        setInvestigations([]);
        setSelectedInvestigation("");
        setProposals([]);
        setSelectedProposal("");

        const result = await get<Investigation[]>(
          `/api/contracts/${encodeURIComponent(selectedContract)}/investigations`,
        );

        setInvestigations(result);

        if (result.length > 0) {
          setSelectedInvestigation(result[0].id);
        }
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not load saved investigations.",
        );
      } finally {
        setLoadingInvestigations(false);
      }
    }

    void loadInvestigations();
  }, [selectedContract]);

  useEffect(() => {
    if (!selectedInvestigation) {
      setProposals([]);
      setSelectedProposal("");
      setSkippedFindings([]);
      return;
    }

    void loadProposals(selectedInvestigation);
  }, [selectedInvestigation]);

  async function loadProposals(investigationId: string) {
    try {
      setLoadingProposals(true);
      setError("");

      const result = await get<Proposal[]>(
        `/api/proposals/investigation/${encodeURIComponent(investigationId)}`,
      );

      setProposals(result);
      setSelectedProposal((current) =>
        result.some((proposal) => proposal.id === current)
          ? current
          : result[0]?.id ?? "",
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load proposals.",
      );
    } finally {
      setLoadingProposals(false);
    }
  }

  async function generateProposals() {
    if (!selectedInvestigation) return;

    try {
      setGenerating(true);
      setError("");
      setNotice("");

      const result = await post<GenerationResult>(
        `/api/proposals/from-investigation/${encodeURIComponent(selectedInvestigation)}`,
      );

      setSkippedFindings(result.skipped_finding_ids ?? []);
      await loadProposals(selectedInvestigation);

      setNotice(
        `${result.proposals.length} proposal(s) generated. ${
          result.skipped_finding_ids?.length ?? 0
        } finding(s) were skipped.`,
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Proposal generation failed.",
      );
    } finally {
      setGenerating(false);
    }
  }

  async function updateStatus(
    proposal: Proposal,
    status: ProposalStatus,
  ) {
    const confirmation =
      status === "resolved"
        ? "Confirm that this proposal has been addressed externally and independently verified?"
        : status === "accepted"
          ? "Accept this proposal for human-approved follow-up? This does not execute any changes."
          : "Reject this proposal?";

    if (!window.confirm(confirmation)) return;

    try {
      setUpdating(true);
      setError("");
      setNotice("");

      await patch(
        `/api/proposals/${encodeURIComponent(proposal.id)}/status`,
        { status },
      );

      await loadProposals(selectedInvestigation);

      setNotice(
        status === "resolved"
          ? "Proposal marked as resolved."
          : `Proposal ${status}.`,
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update proposal.",
      );
    } finally {
      setUpdating(false);
    }
  }

  const activeProposal = proposals.find(
    (proposal) => proposal.id === selectedProposal,
  );

  const selectedContractDetails = contracts.find(
    (contract) => contract.contract_id === selectedContract,
  );

  return (
    <main className="proposals-page">
      <header className="proposals-intro">
        <div className="proposals-eyebrow">03 / HUMAN REVIEW</div>
        <h1>
          Decide what <em>to improve.</em>
        </h1>
        <p>
          Review evidence-backed corrective proposals, understand their risks,
          and make deliberate decisions. Nothing is changed automatically.
        </p>
      </header>

      {error && (
        <div className="proposal-message proposal-error" role="alert">
          {error}
        </div>
      )}

      {notice && (
        <div className="proposal-message proposal-notice" role="status">
          {notice}
        </div>
      )}

      <section className="proposal-selection">
        <div className="proposal-section-heading">
          <span>01</span>
          <div>
            <h2>Choose an investigation</h2>
            <p>Proposals are generated from saved investigation evidence.</p>
          </div>
        </div>

        <div className="proposal-select-grid">
          <label>
            <span>Contract</span>
            <select
              value={selectedContract}
              onChange={(event) => setSelectedContract(event.target.value)}
              disabled={loadingContracts || contracts.length === 0}
            >
              {contracts.length === 0 && (
                <option value="">No contracts available</option>
              )}

              {contracts.map((contract) => (
                <option
                  key={contract.contract_id}
                  value={contract.contract_id}
                >
                  {contract.experiment_name || contract.contract_id}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span>Saved investigation</span>
            <select
              value={selectedInvestigation}
              onChange={(event) =>
                setSelectedInvestigation(event.target.value)
              }
              disabled={loadingInvestigations || investigations.length === 0}
            >
              {investigations.length === 0 && (
                <option value="">No investigations available</option>
              )}

              {investigations.map((investigation) => (
                <option key={investigation.id} value={investigation.id}>
                  {investigation.id} · {investigation.readiness}
                </option>
              ))}
            </select>
          </label>
        </div>

        {selectedContractDetails && (
          <div className="proposal-contract-context">
            <span>SELECTED CONTRACT</span>
            <strong>
              {selectedContractDetails.experiment_name ||
                selectedContractDetails.contract_id}
            </strong>
            {selectedContractDetails.description && (
              <p>{selectedContractDetails.description}</p>
            )}
          </div>
        )}

        <div className="proposal-generation">
          <div>
            <strong>Evidence-backed proposal generation</strong>
            <p>
              Generate recommendations from the selected saved investigation.
              Existing proposals are retained.
            </p>
          </div>

          <button
            className="proposal-primary-button"
            onClick={generateProposals}
            disabled={!selectedInvestigation || generating}
          >
            {generating ? "Generating..." : "Generate proposals"}
          </button>
        </div>
      </section>

      <section className="proposal-workspace">
        <div className="proposal-section-heading">
          <span>02</span>
          <div>
            <h2>Proposal review</h2>
            <p>
              Inspect the recommendation and its evidence before making a
              decision.
            </p>
          </div>
        </div>

        {loadingContracts || loadingInvestigations || loadingProposals ? (
          <div className="proposal-empty">
            <span className="proposal-empty-mark">...</span>
            <h3>Loading review workspace</h3>
            <p>Retrieving saved investigation and proposal records.</p>
          </div>
        ) : !selectedInvestigation ? (
          <div className="proposal-empty">
            <span className="proposal-empty-mark">01</span>
            <h3>No saved investigation selected</h3>
            <p>
              Run an investigation first. Its saved findings can then be
              reviewed here.
            </p>
          </div>
        ) : proposals.length === 0 ? (
          <div className="proposal-empty">
            <span className="proposal-empty-mark">02</span>
            <h3>No proposals generated yet</h3>
            <p>
              Generate proposals from this investigation to begin reviewing
              evidence-backed recommendations.
            </p>
          </div>
        ) : (
          <div className="proposal-review-grid">
            <aside className="proposal-list">
              <div className="proposal-list-heading">
                <span>GENERATED PROPOSALS</span>
                <strong>{proposals.length}</strong>
              </div>

              {proposals.map((proposal) => (
                <button
                  key={proposal.id}
                  className={`proposal-list-item ${
                    selectedProposal === proposal.id ? "active" : ""
                  }`}
                  onClick={() => setSelectedProposal(proposal.id)}
                >
                  <span className="proposal-list-type">
                    {proposal.proposal_type}
                  </span>
                  <strong>{proposal.title}</strong>
                  <span className={`proposal-status status-${proposal.status}`}>
                    {proposal.status}
                  </span>
                </button>
              ))}
            </aside>

            <div className="proposal-detail">
              {activeProposal ? (
                <>
                  <div className="proposal-detail-top">
                    <div>
                      <span className="proposal-detail-eyebrow">
                        {activeProposal.proposal_type} ·{" "}
                        {activeProposal.check_name}
                      </span>
                      <h2>{activeProposal.title}</h2>
                    </div>
                    <span
                      className={`proposal-status status-${activeProposal.status}`}
                    >
                      {activeProposal.status}
                    </span>
                  </div>

                  <div className="proposal-detail-section">
                    <h3>The problem</h3>
                    <p>{activeProposal.problem}</p>
                  </div>

                  <div className="proposal-detail-section">
                    <h3>Recommended action</h3>
                    <p>{activeProposal.action}</p>
                  </div>

                  <div className="proposal-detail-section">
                    <h3>Why this is recommended</h3>
                    <p>{activeProposal.rationale}</p>
                  </div>

                  <div className="proposal-detail-section">
                    <h3>Risk assessment</h3>
                    <p>{activeProposal.risk || "No risk assessment recorded."}</p>
                  </div>

                  <div className="proposal-comparison">
                    <div>
                      <span>EXPECTED</span>
                      <pre>{displayValue(activeProposal.expected)}</pre>
                    </div>
                    <div>
                      <span>OBSERVED</span>
                      <pre>{displayValue(activeProposal.observed)}</pre>
                    </div>
                  </div>

                  <div className="proposal-detail-section">
                    <h3>Verification plan</h3>
                    {activeProposal.verification_plan?.length ? (
                      <ol>
                        {activeProposal.verification_plan.map((step, index) => (
                          <li key={`${index}-${step}`}>{step}</li>
                        ))}
                      </ol>
                    ) : (
                      <p>No verification steps recorded.</p>
                    )}
                  </div>

                  <div className="proposal-detail-section">
                    <h3>Evidence references</h3>
                    {activeProposal.evidence_refs?.length ? (
                      <div className="proposal-evidence-refs">
                        {activeProposal.evidence_refs.map((reference) => (
                          <code key={reference}>{reference}</code>
                        ))}
                      </div>
                    ) : (
                      <p>No evidence references recorded.</p>
                    )}
                  </div>

                  <div className="proposal-traceability">
                    <span>TRACEABILITY</span>
                    <p>
                      Finding: <code>{activeProposal.finding_id}</code>
                    </p>
                    <p>
                      Investigation:{" "}
                      <code>{activeProposal.investigation_id}</code>
                    </p>
                    <p>Created: {formatDate(activeProposal.created_at)}</p>
                    <p>Updated: {formatDate(activeProposal.updated_at)}</p>
                  </div>

                  <div className="proposal-decision">
                    <div>
                      <h3>Human decision</h3>
                      <p>
                        Acceptance records approval for follow-up. It does not
                        execute the recommended action.
                      </p>
                    </div>

                    {activeProposal.status === "proposed" && (
                      <div className="proposal-actions">
                        <button
                          className="proposal-accept"
                          disabled={updating}
                          onClick={() =>
                            updateStatus(activeProposal, "accepted")
                          }
                        >
                          Accept proposal
                        </button>
                        <button
                          className="proposal-reject"
                          disabled={updating}
                          onClick={() =>
                            updateStatus(activeProposal, "rejected")
                          }
                        >
                          Reject
                        </button>
                      </div>
                    )}

                    {activeProposal.status === "accepted" && (
                      <div className="proposal-actions">
                        <button
                          className="proposal-accept"
                          disabled={updating}
                          onClick={() =>
                            updateStatus(activeProposal, "resolved")
                          }
                        >
                          Mark externally verified
                        </button>
                        <button
                          className="proposal-reject"
                          disabled={updating}
                          onClick={() =>
                            updateStatus(activeProposal, "rejected")
                          }
                        >
                          Reject
                        </button>
                      </div>
                    )}

                    {(activeProposal.status === "rejected" ||
                      activeProposal.status === "resolved") && (
                      <p className="proposal-terminal-note">
                        This proposal has reached a final status. No further
                        status changes are available.
                      </p>
                    )}
                  </div>
                </>
              ) : (
                <div className="proposal-empty">
                  <h3>Select a proposal</h3>
                  <p>Choose a proposal from the list to inspect its details.</p>
                </div>
              )}
            </div>
          </div>
        )}

        {skippedFindings.length > 0 && (
          <div className="proposal-skipped">
            <strong>Findings not converted into proposals</strong>
            <p>
              The proposal generator skipped {skippedFindings.length} finding(s).
            </p>
            <div className="proposal-evidence-refs">
              {skippedFindings.map((id) => (
                <code key={id}>{id}</code>
              ))}
            </div>
          </div>
        )}
      </section>

      <footer className="proposal-safety-note">
        <strong>EXPERA / REVIEW BOUNDARY</strong>
        <p>
          EXPERA records recommendations and human decisions. Corrective
          actions happen outside this workspace. Resolution should only be
          recorded after external work and independent verification.
        </p>
      </footer>
    </main>
  );
}
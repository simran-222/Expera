import "./Experiments.css";
import RuntimeExperiment from "./RuntimeExperiment";
import { useState } from "react";
import { post, get } from "../api";
import type { PlanSummary } from "../types";

interface PlanInput {
  experiment_name: string;
  description: string;
  hypothesis: string;
  project_id: number;
  environment_id: string;
  feature_name: string;
  control_variant: string;
  treatment_variant: string;
  control_allocation: number;
  treatment_allocation: number;
  primary_metric_name: string;
  metric_event_name: string;
  metric_definition: string;
  expected_measurement_behavior: string;
  owner?: string;
}

interface GeneratedPlan {
  plan_id: string;
  lifecycle_state: string;
  generated_summary: string;
  proposed_integrity_checks: string[];
  proposed_identity_requirements: string[];
  proposed_required_events: string[];
  proposed_required_evidence: string[];
  proposed_exposure_metric_relationship?: string;
  issues: Array<{
    code: string;
    severity: string;
    message: string;
    field?: string;
  }>;
  source_input: PlanInput;
  created_at: string;
}

const initialForm: PlanInput = {
  experiment_name: "",
  description: "",
  hypothesis: "",
  project_id: 1,
  environment_id: "",
  feature_name: "",
  control_variant: "control",
  treatment_variant: "treatment",
  control_allocation: 50,
  treatment_allocation: 50,
  primary_metric_name: "",
  metric_event_name: "",
  metric_definition: "",
  expected_measurement_behavior: "",
  owner: "",
};

export default function Experiments() {
  const [form, setForm] = useState<PlanInput>(initialForm);
  const [plans, setPlans] = useState<PlanSummary[]>([]);
  const [generated, setGenerated] = useState<GeneratedPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  function update<K extends keyof PlanInput>(key: K, value: PlanInput[K]) {
    setForm((previous) => ({ ...previous, [key]: value }));
  }

  async function loadPlans() {
    setLoading(true);
    setError("");
    try {
      const result = await get<PlanSummary[]>("/api/plans");
      setPlans(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load plans.");
    } finally {
      setLoading(false);
    }
  }

  async function generatePlan(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setNotice("");
    setGenerated(null);

    try {
      const result = await post<GeneratedPlan>("/api/plans", form);
      setGenerated(result);
      setNotice("Integrity plan generated and saved successfully.");
      await loadPlans();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to generate plan.");
    } finally {
      setLoading(false);
    }
  }

  async function inspectPlan(planId: string) {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const result = await get<GeneratedPlan>(`/api/plans/${planId}`);
      setGenerated(result);
      setNotice("Saved plan loaded.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to retrieve plan.");
    } finally {
      setLoading(false);
    }
  }

  async function convertPlan() {
    if (!generated || generated.lifecycle_state !== "VALID") return;

    setLoading(true);
    setError("");
    setNotice("");

    try {
      const result = await post<{ plan: GeneratedPlan; already_converted: boolean }>(
        `/api/plans/${generated.plan_id}/convert`,
      );
      setGenerated(result.plan);
      setNotice(
        result.already_converted
          ? "Plan already converted. Existing contract retrieved."
          : "Plan converted to an integrity contract successfully.",
      );
      await loadPlans();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to convert plan.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="experiments-workspace">
      <div className="workspace-heading">
        <div>
          <p className="eyebrow">EXPERIMENT INTEGRITY</p>
          <h1>Experiment planning</h1>
          <p>
            Define an experiment and generate a structured integrity blueprint
            before investigating its live configuration.
          </p>
        </div>
        <button className="secondary-button" onClick={loadPlans} disabled={loading}>
          {loading ? "Loading..." : "Refresh plans"}
        </button>
      </div>

      {error && <div className="feedback feedback-error">{error}</div>}
      {notice && <div className="feedback feedback-success">{notice}</div>}

      <form className="plan-form" onSubmit={generatePlan}>
        <div className="form-section">
          <h2>Experiment overview</h2>
          <div className="form-grid">
            <label className="field field-wide">
              Experiment name
              <input
                required
                value={form.experiment_name}
                onChange={(e) => update("experiment_name", e.target.value)}
                placeholder="Checkout redesign experiment"
              />
            </label>

            <label className="field field-wide">
              Description
              <textarea
                required
                rows={3}
                value={form.description}
                onChange={(e) => update("description", e.target.value)}
                placeholder="Describe what is being tested..."
              />
            </label>

            <label className="field field-wide">
              Hypothesis
              <textarea
                required
                rows={3}
                value={form.hypothesis}
                onChange={(e) => update("hypothesis", e.target.value)}
                placeholder="If we change X, then Y should improve because..."
              />
            </label>

            <label className="field">
              Project ID
              <input
                required
                type="number"
                min={1}
                value={form.project_id}
                onChange={(e) => update("project_id", Number(e.target.value))}
              />
            </label>

            <label className="field">
              Environment ID
              <input
                required
                value={form.environment_id}
                onChange={(e) => update("environment_id", e.target.value)}
                placeholder="Environment identifier"
              />
            </label>

            <label className="field field-wide">
              Feature name
              <input
                required
                value={form.feature_name}
                onChange={(e) => update("feature_name", e.target.value)}
                placeholder="checkout_redesign"
              />
            </label>
          </div>
        </div>

        <div className="form-section">
          <h2>Variant configuration</h2>
          <div className="form-grid">
            <label className="field">
              Control variant
              <input
                required
                value={form.control_variant}
                onChange={(e) => update("control_variant", e.target.value)}
              />
            </label>

            <label className="field">
              Treatment variant
              <input
                required
                value={form.treatment_variant}
                onChange={(e) => update("treatment_variant", e.target.value)}
              />
            </label>

            <label className="field">
              Control allocation (%)
              <input
                required
                type="number"
                min={0}
                max={100}
                step="0.1"
                value={form.control_allocation}
                onChange={(e) => update("control_allocation", Number(e.target.value))}
              />
            </label>

            <label className="field">
              Treatment allocation (%)
              <input
                required
                type="number"
                min={0}
                max={100}
                step="0.1"
                value={form.treatment_allocation}
                onChange={(e) => update("treatment_allocation", Number(e.target.value))}
              />
            </label>
          </div>

          <div className={`allocation-indicator ${
            Math.abs(form.control_allocation + form.treatment_allocation - 100) < 0.000001
              ? "allocation-valid"
              : "allocation-invalid"
          }`}>
            Total allocation: {(form.control_allocation + form.treatment_allocation).toFixed(1)}%
            {Math.abs(form.control_allocation + form.treatment_allocation - 100) < 0.000001
              ? " — Balanced"
              : " — Must total 100%"}
          </div>
        </div>

        <div className="form-section">
          <h2>Measurement design</h2>
          <div className="form-grid">
            <label className="field">
              Primary metric
              <input
                required
                value={form.primary_metric_name}
                onChange={(e) => update("primary_metric_name", e.target.value)}
                placeholder="Conversion rate"
              />
            </label>

            <label className="field">
              Metric event name
              <input
                required
                value={form.metric_event_name}
                onChange={(e) => update("metric_event_name", e.target.value)}
                placeholder="checkout_completed"
              />
            </label>

            <label className="field field-wide">
              Metric definition
              <textarea
                required
                rows={3}
                value={form.metric_definition}
                onChange={(e) => update("metric_definition", e.target.value)}
                placeholder="How is this metric calculated?"
              />
            </label>

            <label className="field field-wide">
              Expected measurement behavior
              <textarea
                required
                rows={3}
                value={form.expected_measurement_behavior}
                onChange={(e) => update("expected_measurement_behavior", e.target.value)}
                placeholder="Describe the expected event and attribution behavior..."
              />
            </label>

            <label className="field field-wide">
              Owner (optional)
              <input
                value={form.owner ?? ""}
                onChange={(e) => update("owner", e.target.value)}
                placeholder="Experiment owner"
              />
            </label>
          </div>
        </div>

        <div className="form-actions">
          <button
            className="primary-button"
            type="submit"
            disabled={
              loading ||
              Math.abs(form.control_allocation + form.treatment_allocation - 100) > 0.000001
            }
          >
            {loading ? "Generating..." : "Generate integrity plan"}
          </button>
        </div>
      </form>

      {generated && (
        <div className="generated-plan">
          <div className="generated-heading">
            <div>
              <p className="eyebrow">GENERATED BLUEPRINT</p>
              <h2>{generated.source_input.experiment_name}</h2>
            </div>
            <span className={`status-badge status-${generated.lifecycle_state.toLowerCase()}`}>
              {generated.lifecycle_state}
            </span>
          </div>

          <p className="generated-summary">{generated.generated_summary}</p>

          <div className="disclaimer">
            Planning and structural validation only. Live configuration and
            instrumentation have not been verified.
          </div>

          <div className="form-actions">
            <button
              className="primary-button"
              type="button"
              onClick={convertPlan}
              disabled={loading || generated.lifecycle_state !== "VALID"}
            >
              {generated.lifecycle_state === "CONVERTED"
                ? "Contract created"
                : generated.lifecycle_state === "VALID"
                  ? loading ? "Converting..." : "Convert to contract"
                  : "Conversion requires a VALID plan"}
            </button>
          </div>

          <div className="blueprint-grid">
            <div className="blueprint-card">
              <h3>Integrity checks</h3>
              <ul>
                {generated.proposed_integrity_checks.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="blueprint-card">
              <h3>Identity requirements</h3>
              <ul>
                {generated.proposed_identity_requirements.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="blueprint-card">
              <h3>Required events</h3>
              <ul>
                {generated.proposed_required_events.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="blueprint-card">
              <h3>Evidence sources</h3>
              <ul>
                {generated.proposed_required_evidence.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </div>
          </div>

          {generated.proposed_exposure_metric_relationship && (
            <div className="blueprint-card relationship-card">
              <h3>Exposure & metric relationship</h3>
              <p>{generated.proposed_exposure_metric_relationship}</p>
            </div>
          )}

          <div className="issues-section">
            <h3>Plan validation</h3>
            {generated.issues.map((issue, index) => (
              <div className="issue-row" key={`${issue.code}-${index}`}>
                <span className={`issue-severity severity-${issue.severity.toLowerCase()}`}>
                  {issue.severity}
                </span>
                <div>
                  <strong>{issue.code.replace(/_/g, " ")}</strong>
                  <p>{issue.message}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="saved-plans">
        <div className="saved-heading">
          <div>
            <p className="eyebrow">PERSISTED WORK</p>
            <h2>Saved plans</h2>
          </div>
          <button className="secondary-button" onClick={loadPlans} disabled={loading}>
            Refresh
          </button>
        </div>

        {plans.length === 0 ? (
          <div className="empty-state">
            <h3>No plans loaded</h3>
            <p>Refresh to retrieve saved plans from the backend.</p>
          </div>
        ) : (
          <div className="saved-plan-list">
            {plans.map((plan) => (
              <button
                className="saved-plan-row"
                key={plan.plan_id}
                onClick={() => inspectPlan(plan.plan_id)}
              >
                <div>
                  <strong>{plan.plan_id}</strong>
                  <span>{plan.status ?? "Saved plan"}</span>
                </div>
                <span className="row-arrow">View →</span>
              </button>
            ))}
          </div>
        )}
      </div>
      <RuntimeExperiment />
    </section>
  );
}


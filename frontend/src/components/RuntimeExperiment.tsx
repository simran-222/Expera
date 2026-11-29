import { useState } from "react";
import {
  initializeExperiment,
  trackCheckoutCompleted,
} from "../flagsmithRuntime";

const DEMO_IDENTITY = "expera_demo_user_001";

export default function RuntimeExperiment() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ enabled: boolean; value: unknown } | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function evaluate() {
    setLoading(true);
    setError("");
    setMessage("");

    try {
      const evaluation = await initializeExperiment(DEMO_IDENTITY);
      setResult(evaluation);
      setMessage("Flagsmith evaluation completed for the demo identity.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Flagsmith evaluation failed.");
    } finally {
      setLoading(false);
    }
  }

  async function completeCheckout() {
    setLoading(true);
    setError("");
    setMessage("");

    try {
      await trackCheckoutCompleted(DEMO_IDENTITY);
      setMessage("Demo conversion event submitted to Flagsmith.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Event submission failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="form-section">
      <h2>Live experiment runtime</h2>
      <p>
        Evaluate the checkout feature with Flagsmith and record a conversion
        event against the same demo identity.
      </p>

      <div className="form-actions">
        <button className="primary-button" onClick={evaluate} disabled={loading}>
          {loading ? "Connecting..." : "Evaluate with Flagsmith"}
        </button>
        <button
          className="secondary-button"
          onClick={completeCheckout}
          disabled={loading || !result}
        >
          Record demo checkout
        </button>
      </div>

      {result && (
        <div className="blueprint-card">
          <h3>Live flag evaluation</h3>
          <p>Feature: checkout_redesign</p>
          <p>Enabled: {String(result.enabled)}</p>
          <p>Returned value: {String(result.value ?? "No value returned")}</p>
          <p>Identity: {DEMO_IDENTITY}</p>
        </div>
      )}

      {message && <div className="feedback feedback-success">{message}</div>}
      {error && <div className="feedback feedback-error">{error}</div>}

      <div className="disclaimer">
        Demo identity and synthetic checkout event only. Event submission does
        not establish statistical significance or prove an experiment is running.
      </div>
    </section>
  );
}

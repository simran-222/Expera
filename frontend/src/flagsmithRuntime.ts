import { createFlagsmithInstance } from "@flagsmith/flagsmith";

const flagsmith = createFlagsmithInstance();

let initialization: Promise<void> | null = null;

export async function initializeExperiment(identity: string) {
  const environmentID = import.meta.env.VITE_FLAGSMITH_ENVIRONMENT_KEY;

  if (!environmentID) {
    throw new Error("Flagsmith environment key is missing.");
  }

  if (!initialization) {
    initialization = flagsmith.init({
      environmentID,
      enableEvents: true,
      onError: (error) => console.error("Flagsmith error:", error),
    });
  }

  await initialization;
  await flagsmith.identify(identity);

  const experiment = flagsmith.getExperimentFlag("checkout_redesign");

  flagsmith.trackExposureEvent("checkout_redesign", { identifier: identity });

  return {
    enabled: experiment?.enabled ?? false,
    value: experiment?.value ?? null,
  };
}

export async function trackCheckoutCompleted(identity: string) {
  flagsmith.trackEvent("checkout_completed", {
    identifier: identity,
  });

  await flagsmith.flushEvents();
}



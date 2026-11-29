# EXPERA — Experiment Integrity Agent

EXPERA is an experiment integrity workspace.

It helps developers plan feature-flag experiments, inspect live configuration, identify integrity gaps, trace findings to evidence, review corrective proposals and generate investigation reports.

## The Problem

Feature-flag experiments involve more than switching a feature on or off. A valid experiment depends on configuration, variant definitions, traffic allocation, measurement, participant assignment and the relationship between exposure and conversion events.

These details can be spread across configuration dashboards, code, analytics and team documentation. Developers may not have a single workflow for checking what is configured, what has actually been verified and what still needs investigation.

EXPERA brings these checks together into one structured workflow.

## What EXPERA Does

- Creates structured experiment integrity contracts.
- Validates experiment plans before live investigation.
- Inspects permitted Flagsmith project and environment configuration.
- Uses both Flagsmith Management API and Edge API.
- Generates findings with traceable evidence.
- Identifies checks that are passed, failed or remain unverified.
- Generates evidence-backed corrective proposals.
- Supports explicit human acceptance or rejection of proposals.
- Keeps corrective work outside the application.
- Supports independent re-investigation and verification.
- Generates integrity reports with findings, evidence coverage, decisions and unresolved checks.

## Workflow

```mermaid
flowchart TD
    A[Define experiment contract] --> B[Validate experiment plan]
    B --> C[Inspect live Flagsmith configuration]
    C --> D[Run integrity investigation]
    D --> E[Persist findings and evidence]
    E --> F[Generate corrective proposals]
    F --> G{Human review}
    G -->|Accept| I[External corrective work]
    G -->|Reject| J[Record rejection]
    I --> K[Independent verification]
    K --> L[Record verified resolution]
    E --> M[Generate integrity report]
    G --> M
    L --> M
    J --> M
```

## How It Works

### 1. Experiment Planning

Developers define an experiment contract containing details such as:

- Experiment name and description
- Hypothesis
- Flagsmith project and environment
- Feature flag
- Control and treatment variants
- Traffic allocation
- Primary metric and event
- Metric definition
- Expected experiment behaviour
- Ownership information

EXPERA validates the structure of the contract and creates a planning blueprint.

Planning validation is not presented as proof that a live experiment is correctly configured.

### 2. Live Flagsmith Inspection

EXPERA uses Flagsmith to inspect the actual feature configuration.

**Management API**

Used to retrieve permitted project, feature and environment configuration information.

**Edge API**

Used to independently inspect SDK-visible feature states.

The integration is restricted to the configured project and environment boundaries. Live configuration inspection is read-only.

### 3. Integrity Investigation

The investigation engine evaluates experiment requirements and produces structured findings.

Each finding has a status and supporting evidence where available.

Checks may cover:

- Experiment contract binding
- Variant definitions
- Traffic allocation
- Feature existence
- Feature type
- Environment feature state
- Edge API visibility
- Variation configuration
- Assignment consistency
- Metric instrumentation
- Exposure and conversion linkage
- Custom integrity requirements

Not every check can be verified from configuration alone. EXPERA preserves unverified results rather than presenting missing evidence as a successful check.

### 4. Evidence

Investigation results are persisted so that findings can be traced to the evidence used during evaluation.

Reports include evidence references and coverage information to help reviewers understand which conclusions are supported and which checks remain unresolved.

### 5. Corrective Proposals

EXPERA generates proposals based on investigation findings.

Proposals describe follow-up work that may help address an integrity gap. They are not automatically executed.

### 6. Human Review

A reviewer can accept or reject a corrective proposal.

Accepting a proposal records the decision. It does not execute an external configuration change.

Corrective work is performed outside EXPERA. The application does not automatically modify live feature configurations.

### 7. Independent Verification

After external corrective work has been completed, a new investigation can be used to evaluate the relevant requirement.

A resolution should only be recorded as verified when the verification process provides sufficient evidence.

### 8. Integrity Reports

Reports consolidate:

- Investigation summary
- Findings and their statuses
- Evidence records
- Evidence-reference coverage
- Corrective proposals
- Human decisions
- Verification status
- Unresolved checks
- Limitations

Reports can be reviewed and printed or saved using the browser's print functionality.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python |
| API framework | FastAPI |
| Validation | Pydantic |
| Database | SQLite |
| HTTP client | HTTPX |
| Backend testing | Pytest |
| Frontend | React |
| Frontend language | TypeScript |
| Frontend tooling | Vite |
| Feature flag platform | Flagsmith |
| Integration | Flagsmith Management API and Edge API |

## Architecture

### Backend

The backend is responsible for:

- Contract creation and validation
- Experiment planning
- Flagsmith configuration inspection
- Investigation execution
- Findings and evidence persistence
- Proposal generation
- Human review workflow
- Report data

The backend is organised into API routes, services, models and repositories.

### Frontend

The frontend provides the workspace for:

- Experiment planning
- Investigation selection and execution
- Findings and evidence review
- Corrective proposal review
- Human decisions
- Integrity reports

### Database

SQLite stores application records including contracts, plans, investigations, findings, evidence and workflow information.

## Why Flagsmith Matters

Flagsmith is an integral part of EXPERA's live investigation workflow.

The application uses real Flagsmith configuration to evaluate experiment-related checks. This is not simply a feature-flag toggle included as a decorative integration.

Without an available Flagsmith connection, fresh live configuration inspections cannot be completed. Previously saved application data and other functionality may still be available.

## Safety Boundaries

- Live Flagsmith inspection is read-only.
- Project and environment access is boundary-restricted.
- Credentials are kept in local environment configuration.
- No automatic production configuration changes are performed.
- Corrective proposals require explicit human review.
- Accepting a proposal does not execute it.
- Corrective work takes place externally.
- Verification is separate from proposal acceptance.
- Unverified checks are not automatically treated as passing.

## Local Setup

### Prerequisites

- Python
- Node.js and npm
- A Flagsmith account and appropriately scoped credentials for live inspection

### 1. Clone the Repository

```bash
git clone https://github.com/simran-222/Expera.git
cd Expera
```

### 2. Configure Environment Variables

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

### 3. Start the Backend

```powershell
cd backend
python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Start the backend:

```powershell
uvicorn app.main:app --reload
```

### 4. Start the Frontend

Open a second terminal at the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Open the local address provided by Vite.

### 5. Run Backend Tests

From the backend directory:

```powershell
pytest
```

## Demonstration Workflow

A demonstration can follow this sequence:

1. Create an experiment contract.
2. Generate and validate a planning blueprint.
3. Connect to the permitted Flagsmith project and environment.
4. Run a live integrity investigation.
5. Review findings and evidence.
6. Generate corrective proposals.
7. Accept or reject a proposal through human review.
8. Perform any required corrective work externally.
9. Re-investigate to verify the relevant changes.
10. Generate and review the integrity report.

## Project Structure

```text
Expera/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── services/
│   │   │   ├── contracts/
│   │   │   ├── custom_rules/
│   │   │   ├── execution/
│   │   │   ├── flagsmith/
│   │   │   ├── investigation/
│   │   │   ├── planning/
│   │   │   ├── proposals/
│   │   │   └── workflow/
│   │   └── ...
│   └── tests/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   └── ...
│   └── ...
├── .env.example
├── .gitignore
└── README.md
```


EXPERA focuses on making feature-flag experiment integrity easier to investigate, review and verify through a structured developer workflow.


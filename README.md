# SentinelRank

SentinelRank is an explainable identity-security alert prioritisation system.

It ingests authentication events, converts provider-specific data into a common schema, enriches each event with behavioural context, and assigns an investigation priority using deterministic rules and machine-learning signals.

> **Project status:** Planning and initial development.

## Problem

Security teams can receive more alerts than analysts can investigate manually. Alerts are often presented without enough context, forcing analysts to spend time reconstructing what happened before deciding whether an event is important.

SentinelRank is intended to reduce that workload by answering three questions:

1. What happened?
2. Why might it be suspicious?
3. How urgently should an analyst investigate it?

The system is decision support. It does not autonomously block users, disable accounts, or replace security analysts.

## Initial Scope

The first version focuses on identity and authentication activity, including:

- successful and failed logins
- repeated authentication failures
- access from new devices
- access from unfamiliar locations
- privileged-account activity
- one source targeting multiple accounts
- successful authentication following repeated failures

The project will initially accept normalised JSON events. A provider-specific integration, such as Microsoft Entra ID or GitHub audit logs, will be added after the core workflow is functional.

## Product Goal

The first complete vertical slice will:

> Accept an authentication event, store it, calculate contextual security signals, assign an explainable risk score, and return a ranked alert for analyst review.

Machine learning will be introduced after the deterministic event-processing workflow works end to end.

## System Flow

```text
Raw identity event
        |
        v
Ingestion adapter
        |
        v
Canonical event schema
        |
        v
Persistence and historical lookup
        |
        v
Feature enrichment
        |
        +------> Deterministic rules
        |
        +------> ML probability model
        |
        v
Hybrid risk-scoring service
        |
        v
Ranked alert and explanation
        |
        v
Analyst investigation and feedback
```

## Canonical Authentication Event

Provider adapters will convert raw events into a stable internal schema.

```json
{
  "event_id": "evt_01J5A2D4M9",
  "source": "generic_json",
  "occurred_at": "2026-08-05T02:43:00Z",
  "user_id": "user-183",
  "event_type": "authentication_attempt",
  "outcome": "failure",
  "source_ip": "198.51.100.24",
  "country": "GB",
  "device_id": null,
  "is_privileged": true
}
```

Normalisation keeps the scoring, storage, and investigation layers independent of any specific identity provider.

## Enrichment Features

A useful alert cannot rely only on fields contained in the current event. SentinelRank will calculate historical and behavioural features such as:

- `failures_from_ip_10m`
- `distinct_users_targeted_by_ip_10m`
- `user_failures_30m`
- `is_new_device_for_user`
- `is_new_country_for_user`
- `hours_since_previous_login`
- `is_outside_normal_hours`
- `successful_login_after_failures`
- `account_criticality`

These features will be derived from stored event history using explicit time windows.

## Deterministic Rule Baseline

The first working scorer will use transparent security rules before introducing machine learning.

Initial rules may include:

| Rule | Condition |
| --- | --- |
| `R001` | Privileged account authenticates from a new device |
| `R002` | More than 10 failed attempts occur within five minutes |
| `R003` | One source IP targets several user accounts |
| `R004` | A successful login follows repeated failures |
| `R005` | Authentication occurs outside the user's normal hours |

Each rule match will record:

- a stable rule identifier
- its score contribution
- the evidence used
- a human-readable explanation

## Machine-Learning Role

Machine learning will complement the rules engine rather than replace it.

The initial model will estimate the probability that an event resembles previously confirmed malicious activity. Logistic regression will provide the first interpretable baseline. Tree-based models may then be evaluated when justified by measured performance.

Model evaluation will consider:

- precision
- recall
- F1 score
- precision-recall AUC
- probability calibration
- confusion matrix
- false-positive and false-negative costs
- performance across important event groups

Accuracy alone is not sufficient because malicious activity is likely to be rare.

## Probability, Impact, and Risk

These concepts are intentionally separated:

- **Model probability:** How similar is the event to previously malicious events?
- **Contextual impact:** How damaging could the event be if genuine?
- **Rule score:** Which explicit suspicious conditions were observed?
- **Risk score:** How urgently should the event be investigated?

An early hybrid score may combine these signals:

```text
risk score = model signal + rule signal + account criticality
```

The exact weighting will be documented, tested, and treated as a versioned policy rather than hidden inside application code.

## Example Alert Response

```json
{
  "alert_id": "alert_01J5A31E7Q",
  "event_id": "evt_01J5A2D4M9",
  "risk_score": 87,
  "severity": "high",
  "model_probability": 0.71,
  "model_version": "identity-logreg-0.1.0",
  "matched_rules": [
    {
      "rule_id": "R001",
      "score_contribution": 20,
      "explanation": "A privileged account was accessed from a device not previously associated with the user."
    },
    {
      "rule_id": "R003",
      "score_contribution": 18,
      "explanation": "The source IP targeted six different accounts within ten minutes."
    }
  ],
  "explanation": [
    "The account has elevated privileges.",
    "The device is new for this user.",
    "The source IP recently targeted several accounts."
  ]
}
```

## Analyst Feedback

Analyst feedback is a first-class part of the system.

An alert may be assigned one of the following dispositions:

- `confirmed_malicious`
- `benign`
- `false_positive`
- `expected_activity`
- `duplicate`
- `inconclusive`

The original prediction, model version, rule matches, and score must remain immutable after feedback is submitted. Feedback will be stored separately so historical decisions can be audited and future training datasets can be constructed without rewriting the past.

## Domain Entities

The initial domain model will include:

- `AuthenticationEvent`
- `Alert`
- `Prediction`
- `RuleMatch`
- `Investigation`
- `AnalystDisposition`
- `ModelVersion`
- `ScoringPolicyVersion`

## Planned Technology Stack

- **Language:** Python
- **API:** FastAPI and Pydantic
- **Database:** PostgreSQL and SQLAlchemy
- **Migrations:** Alembic
- **Data and ML:** pandas, NumPy, scikit-learn
- **Model artefacts:** joblib initially
- **Testing:** pytest
- **Infrastructure:** Docker and Docker Compose
- **CI:** GitHub Actions

Kafka, Kubernetes, MLflow, SHAP, and a separate frontend are not required for the first vertical slice.

## Proposed Repository Structure

```text
sentinel-rank/
├── src/
│   └── sentinel_rank/
│       ├── api/
│       │   ├── routes/
│       │   ├── schemas/
│       │   └── dependencies.py
│       ├── ingestion/
│       │   ├── base.py
│       │   ├── generic_json.py
│       │   └── entra_id.py
│       ├── domain/
│       │   ├── events.py
│       │   ├── alerts.py
│       │   └── feedback.py
│       ├── normalization/
│       ├── enrichment/
│       ├── rules/
│       ├── features/
│       ├── models/
│       ├── scoring/
│       ├── persistence/
│       └── monitoring/
├── training/
│   ├── datasets/
│   ├── experiments/
│   ├── pipelines/
│   └── evaluation/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── docs/
│   ├── architecture.md
│   ├── event-schema.md
│   ├── threat-model.md
│   └── model-card.md
├── scripts/
├── migrations/
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
├── .gitignore
└── README.md
```

## Delivery Milestones

### Milestone 1: Event Foundation

- define the canonical authentication event schema
- create a generic JSON ingestion endpoint
- validate incoming events
- persist events in PostgreSQL
- add a sample event generator
- expose event retrieval endpoints
- test valid, invalid, and duplicate events

### Milestone 2: Deterministic Baseline

- calculate historical enrichment features
- implement the first five security rules
- create an explainable risk-scoring policy
- persist alerts and rule matches
- expose a ranked-alert endpoint
- add unit tests for every rule and score contribution

At this milestone, SentinelRank should provide useful output without an ML model.

### Milestone 3: ML Baseline

- select and document a labelled dataset
- define the target variable
- identify and prevent data leakage
- create reproducible train, validation, and test splits
- train a logistic-regression baseline
- calibrate predicted probabilities
- perform error analysis
- version the preprocessing and model artefacts
- compare the model with the deterministic baseline

### Milestone 4: Hybrid Scoring

- combine rule matches, model probability, and account criticality
- store the model and scoring-policy versions with every alert
- provide stable, human-readable explanations
- define behaviour for missing, malformed, and unfamiliar inputs
- add integration tests for end-to-end scoring

### Milestone 5: Analyst Workflow

- create a ranked alert queue
- expose alert detail and timeline views
- support investigation status updates
- accept analyst dispositions
- preserve an immutable prediction history
- export reviewed examples for offline evaluation

### Milestone 6: External Integration

- implement one provider-specific ingestion adapter
- process realistic identity events in shadow mode
- measure alert-ranking quality against analyst outcomes
- monitor input quality, prediction distributions, and model drift
- document privacy, retention, and operational controls

## Initial API Surface

The first API may include:

```text
POST /api/v1/events
GET  /api/v1/events/{event_id}
GET  /api/v1/alerts
GET  /api/v1/alerts/{alert_id}
POST /api/v1/alerts/{alert_id}/dispositions
GET  /health
```

The prediction model will be invoked internally by the scoring workflow rather than exposed as an isolated public model endpoint.

## Key Engineering Questions

- How should event deduplication and idempotency work?
- Which enrichment features can be calculated reliably from limited history?
- How should late and out-of-order events affect time-window features?
- How should rule, model, and impact signals be weighted?
- How can data leakage be detected and prevented?
- How should missing or previously unseen categories be handled?
- How can every alert remain reproducible after model or rule updates?
- How should analyst feedback be converted into training labels?
- How can tenant-specific behaviour be supported without hiding global model failures?
- Which metrics demonstrate reduced analyst workload without concealing missed incidents?

## Non-Goals for the First Version

The first version will not:

- provide general-purpose threat detection across every security domain
- autonomously block identities or suspend accounts
- replace a SIEM, identity provider, or security analyst
- support multi-tenant production deployment
- require a streaming platform or distributed infrastructure
- use deep learning without evidence that it improves the defined workflow
- claim production-grade detection performance based on public or synthetic data

## Responsible Use

SentinelRank is initially an educational and portfolio project. Its outputs must be treated as investigation-priority signals rather than definitive security findings.

Real organisational use would require:

- representative and appropriately governed data
- access controls and audit logging
- tenant isolation
- encryption in transit and at rest
- retention and deletion policies
- privacy and bias analysis
- organisation-specific validation
- human review
- monitoring for degraded performance and distribution drift
- a documented fallback when scoring is unavailable

The system should first be evaluated in shadow mode, where it scores events without changing the organisation's existing response workflow.

## Licence

A licence has not yet been selected.

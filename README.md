# SentinelRank

SentinelRank is a machine-learning security alert prioritisation system. It analyses structured security events, estimates the likelihood that each event is malicious, and ranks alerts so analysts can investigate the highest-risk activity first.

> **Project status:** Planning and initial development.

## Problem

Security teams can receive more alerts than analysts can investigate manually. Many alerts are benign or low priority, while a small number may represent genuine threats.

SentinelRank is intended to reduce alert fatigue by producing an explainable risk assessment for each event rather than treating every alert as equally urgent.

## Objectives

The project will:

- classify security events as likely malicious or benign
- produce a calibrated malicious-event probability
- assign a risk score and severity level
- rank alerts by investigation priority
- explain the features that influenced each prediction
- expose predictions through a versioned API
- store alerts, predictions, model versions, and investigation outcomes

## Example

### Request

```json
{
  "event_type": "failed_login",
  "failed_attempts": 27,
  "source_country": "unknown",
  "is_new_device": true,
  "hour": 3,
  "account_privilege": "admin"
}
```

### Response

```json
{
  "prediction": "malicious",
  "malicious_probability": 0.91,
  "severity": "high",
  "risk_score": 87,
  "model_version": "0.1.0",
  "explanation": [
    "Unusually high number of failed login attempts",
    "Authentication originated from a new device",
    "The target account has administrator privileges"
  ]
}
```

## MVP Scope

The first end-to-end version will:

1. load and validate a labelled security-event dataset
2. perform exploratory data analysis and feature engineering
3. train an interpretable baseline classifier
4. evaluate the model using metrics suited to imbalanced data
5. save the preprocessing and model pipeline as a versioned artefact
6. expose a `POST /api/v1/predictions` endpoint using FastAPI
7. persist submitted alerts and predictions in PostgreSQL
8. display alerts ordered by risk score
9. provide a basic explanation for every prediction
10. run locally with Docker Compose

## Model Evaluation

Accuracy alone is not sufficient because malicious events may be rare. Model selection will consider:

- precision
- recall
- F1 score
- precision-recall AUC
- confusion matrix
- probability calibration
- false-positive and false-negative costs

The initial baseline will use logistic regression. Tree-based models such as random forest and gradient boosting will then be compared against it.

## Proposed Architecture

```text
Security Event
      |
      v
FastAPI Ingestion API
      |
      +----> PostgreSQL
      |
      v
Preprocessing Pipeline
      |
      v
ML Classifier
      |
      v
Probability + Risk Scoring
      |
      v
Explanation + Ranked Alert
```

## Planned Technology Stack

- **Language:** Python
- **Data and ML:** pandas, NumPy, scikit-learn
- **API:** FastAPI, Pydantic
- **Database:** PostgreSQL, SQLAlchemy
- **Model artefacts:** joblib initially; MLflow later
- **Explainability:** model coefficients initially; SHAP later
- **Infrastructure:** Docker, Docker Compose
- **Testing:** pytest
- **CI:** GitHub Actions

## Proposed Repository Structure

```text
sentinel-rank/
├── data/
│   ├── raw/
│   └── processed/
├── notebooks/
├── src/
│   └── sentinel_rank/
│       ├── api/
│       ├── data/
│       ├── features/
│       ├── models/
│       └── services/
├── tests/
├── models/
├── scripts/
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── README.md
```

## Initial Milestones

### Milestone 1: Defensible Baseline

- select and document the dataset
- define the target variable
- identify leakage risks
- create a reproducible train/validation/test split
- train a logistic-regression baseline
- record evaluation metrics and error analysis

### Milestone 2: Prediction Service

- package preprocessing and inference into reusable modules
- persist the trained pipeline
- create health and prediction endpoints
- validate requests and return stable response schemas
- add unit and integration tests

### Milestone 3: Alert Workflow

- persist alerts and predictions
- rank alerts using probability and contextual impact
- allow investigation status updates
- display prediction explanations

### Milestone 4: Production Realism

- add containerised local development
- configure CI checks
- monitor feature and prediction distributions
- track model versions
- document security, privacy, and operational trade-offs

## Key Engineering Questions

This project is intended to explore more than model training. Important questions include:

- How should false positives and false negatives be valued?
- How can data leakage be detected and prevented?
- How should risk combine model probability with asset criticality?
- How should the system behave when input data is missing or unfamiliar?
- How can predictions remain reproducible after a model update?
- How should analyst feedback be stored without immediately contaminating training data?
- How can drift and degraded model performance be detected?

## Non-Goals for the MVP

The MVP will not:

- replace a security analyst
- make automated blocking or account-suspension decisions
- claim production-grade threat detection performance
- use deep learning without evidence that it improves the problem
- ingest live enterprise security logs
- support multi-tenant production deployment

## Responsible Use

SentinelRank is an educational and portfolio project. Predictions must be treated as decision-support signals, not definitive security findings. Any real-world use would require representative data, privacy controls, bias analysis, monitoring, human review, and organisation-specific validation.

## Licence

A licence has not yet been selected.

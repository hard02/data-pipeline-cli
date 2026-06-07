# DataPipeline CLI 🚀

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://python.org)
[![Coverage](https://img.shields.io/badge/coverage-90%25-brightgreen.svg)]()
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**DataPipeline CLI** is an enterprise-grade Data Engineering, Quality, Governance, and Lineage platform. It provides a robust, strictly-typed Python foundation for automating the ingestion, validation, transformation, and auditing of data assets.

Built specifically for modern data platforms, it unifies the entire data lifecycle into a single, cohesive CLI and API ecosystem.

---

## 🌟 Key Features & Engines

This project is not just a script; it is a modular monolith composed of several highly specialized engines:

- **📥 Ingestion Engine**: Chunked, memory-efficient data loading with automatic schema inference.
- **🛡️ Validation Engine**: Strict Pydantic-powered schema enforcement, referential integrity checks, and data quality profiling.
- **🔄 Transformation Engine**: Idempotent data transformations, type coercion, and atomic rollbacks.
- **🕵️ Anomaly Detection**: Statistical analysis to identify data drift and quality outliers.
- **🏛️ Governance Engine**: Master data management, stewardship tracking, and metadata tagging (GDPR/CCPA readiness).
- **🕸️ Lineage Engine**: Graph-based tracking of data provenance and transformation history.
- **🔒 Audit Engine**: Immutable, SHA-256 hashed event logs for regulatory compliance.
- **📊 Reporting Engine**: Automated HTML, Markdown, and CSV generation for data quality reports.

---

## 🏗️ Architecture Stack

- **CLI Framework**: [Click](https://click.palletsprojects.com/) & [Rich](https://rich.readthedocs.io/) for beautiful terminal UI.
- **API Layer**: [FastAPI](https://fastapi.tiangolo.com/) for exposing core engines via REST.
- **Data Processing**: [Pandas](https://pandas.pydata.org/) for vectorized transformations.
- **Data Validation**: [Pydantic](https://docs.pydantic.dev/) for runtime type checking.
- **Persistence**: SQLite (with SQLAlchemy abstractions for future PostgreSQL scaling).

---

## 🚀 Quick Start

### Installation
Ensure you have Python 3.10+ installed.

```bash
# Clone the repository
git clone https://github.com/YourUsername/data-pipeline-cli.git
cd data-pipeline-cli

# Create a virtual environment and install dependencies
python3 -m venv venv
source venv/bin/activate
pip install -e .[dev,stats]
```

### Basic CLI Usage
The CLI exposes all core engines via intuitive commands.

```bash
# Ingest data
datapipeline ingest ./data/source.csv

# Validate data against strict rules
datapipeline validate ./data/source.csv

# Run the full orchestrator pipeline (Ingest -> Validate -> Transform -> Audit)
datapipeline pipeline-run ./data/source.csv --config ./configs/pipeline.yaml
```

---

## 🧪 Testing and Quality

This project is built with test-driven principles, achieving **90.23% code coverage** across 177 unit and integration tests.

```bash
# Run the test suite
make test
# OR
pytest tests/ -v --cov=src
```

---

## 📂 Project Structure

```text
data-pipeline-cli/
├── src/
│   ├── api/            # FastAPI REST endpoints
│   ├── cli/            # Click CLI commands and Display logic
│   ├── pipeline/       # Core Orchestrator
│   ├── ingestion/      # Data loading logic
│   ├── validation/     # Pydantic schema rules
│   ├── transformation/ # Data manipulation
│   ├── anomaly/        # Statistical outlier detection
│   ├── lineage/        # Graph-based provenance
│   ├── governance/     # Stewardship tracking
│   ├── audit/          # Immutable SHA-256 event logging
│   ├── reporting/      # Document generation
│   └── persistence/    # SQLite/SQLAlchemy models
├── tests/              # 177+ Pytest unit & integration tests
├── docs/               # Architecture and functional documentation
├── configs/            # YAML pipeline configurations
└── pyproject.toml      # Project metadata and dependencies
```

---

## 📜 License
This project is licensed under the MIT License.

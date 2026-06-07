# Installation Guide

## Prerequisites

Before installing the DataPipeline CLI, ensure you have the following installed on your system:
- Python 3.9+
- `pip` package manager
- (Optional) `virtualenv` or `conda` for environment isolation

## Installation Steps

### 1. Clone the Repository

```bash
git clone https://github.com/organization/data-pipeline-cli.git
cd data-pipeline-cli
```

### 2. Create a Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install the Package

Install the package in editable mode with all dependencies:

```bash
pip install -e .
```

### 4. Verify Installation

Verify that the CLI is accessible:

```bash
data-pipeline --help
```

You should see an output detailing the available commands (e.g., `ingest`, `transform`, `validate`, `report`).

# Setup Guide

This guide covers the initial setup of the DataPipeline CLI after installation.

## 1. Database Initialization

The pipeline requires a relational database to store persistence, audit, and lineage data. 

Initialize the database schemas:

```bash
data-pipeline governance init-db
```

## 2. Environment Configuration

Create a `.env` file in your working directory or export the following variables:

```bash
export DB_HOST="localhost"
export DB_USER="admin"
export DB_PASS="secret"
export PIPELINE_ENV="production"
```

## 3. Directory Structure Setup

The pipeline requires certain directories for temporary storage, logs, and report output:

```bash
mkdir -p /var/log/data-pipeline
mkdir -p /tmp/pipeline/ingestion
mkdir -p /var/reports/pipeline
```

Ensure the user running the CLI has read/write access to these directories.

## 4. Run a Health Check

Validate the setup using the API health check endpoint:

```bash
# Start the API server in the background
data-pipeline api start &

# Ping the health endpoint
curl http://localhost:8000/health
```

Expected output: `{"status": "healthy"}`

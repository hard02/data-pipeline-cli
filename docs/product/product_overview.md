# Product Overview

## What is DataPipeline CLI?
It is a terminal-based interface that provides engineers with full control over the data ecosystem. Built with Python, it is highly portable and integratable into existing CI/CD pipelines and cron schedulers.

## High-Level Architecture
```mermaid
architecture-beta
    group core(Cloud)[Core Components]
    service cli(server)[CLI Entrypoint] in core
    service exec(server)[Pipeline Executor] in core
    service gov(database)[Governance Engine] in core
    cli -- exec
    exec -- gov
```

## Supported Workflows
| Workflow | Description |
|---|---|
| Ad-hoc execution | Run specific transformations or validations manually for debugging. |
| Scheduled jobs | Trigger `pipeline_run` via cron or orchestration tools like Airflow. |
| Compliance Checks | Run `audit` commands on a schedule to ensure policy adherence. |

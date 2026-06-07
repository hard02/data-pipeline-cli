# Development Guide

## Setup Environment

```mermaid
flowchart LR
    A[Clone Repo] --> B[Create VirtualEnv]
    B --> C[Install Dependencies]
    C --> D[Run Tests]
```

### Steps
1. Create a `venv`: `python3 -m venv venv`
2. Activate: `source venv/bin/activate`
3. Install: `pip install -e .[dev]`

## Adding a New Transformation

1. Create a new transform file in `src/transformation/transforms/`.
2. Inherit from `BaseTransform`.
3. Register the transform in `registry.py`.

| File | Action |
|------|--------|
| `base_transform.py` | Inherit the base class for uniformity. |
| `registry.py` | Add to the transformation registry list. |
| `cli/commands/transform.py` | Ensure the CLI exposes the new transform if applicable. |

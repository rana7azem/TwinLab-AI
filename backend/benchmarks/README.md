# TwinLab AI — LLM Engineering Agent

## Overview

An experimental LLM-powered Engineering Agent that converts
natural-language engineering objectives into structured
autonomous vehicle simulation experiment proposals.

The agent integrates Gemini into the existing LangGraph
workflow while preserving the deterministic baseline.

## Architecture

Engineering Objective
→ Request Understanding
→ Experiment Planning (Baseline or LLM)
→ Pydantic and Deterministic Validation
→ Mock Scenario Preparation
→ Experiment Proposal for Human Review

## Technologies

- Python 3.12
- LangGraph
- LangChain
- Google Gemini
- Pydantic
- Pytest
- Ruff

## Installation

Run from the backend directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
```

## Configuration

```powershell
$env:GOOGLE_API_KEY = Read-Host "Enter Gemini API Key"
$env:ENGINEERING_LLM_MODEL = "gemini-3.1-flash-lite"
```

Never commit API keys to the repository.

## Interactive Demo

```powershell
.\.venv\Scripts\python.exe -m benchmarks.demo
```

## Automated Testing

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

Last recorded result: 42 tests passed.

## Benchmarking

The benchmark compares the deterministic baseline and
Gemini models across eight engineering objectives.

Additional held-out objectives evaluate generalization.

To run a new trial, select an unused trial number:

```powershell
.\.venv\Scripts\python.exe -m benchmarks.benchmark_engineering --trial 3
```

## Experimental Results

| Model | Execution Success | Full Constraint Match |
|---|---:|---:|
| Deterministic Baseline | 100% | 0% |
| Gemini 3.1 Flash Lite | 81.25% | 81.25% |
| Gemini 3.5 Flash Lite | 75% | 75% |
| Gemini 3.5 Flash | 0% | 0% |

These results represent the recorded timed experiments.
They are not general model accuracy estimates.

Gemini 3.1 Flash Lite is provisionally recommended
based on the observed benchmark results.

## Visualizations

Generated outputs are available in:

- `benchmarks/results/`
- `benchmarks/visualizations/`
- `benchmarks/final_visualizations/`
- `benchmarks/demo_outputs/`

## Limitations

- Basic schema and deterministic validation only.
- Limited benchmark sample size.
- External API availability and latency.
- No production simulation execution.
- No CARLA integration.

## Future Work

- Backend API integration.
- Frontend integration.
- Enhanced engineering validation.
- End-to-end testing.
- CARLA integration.

## Development Branch

experimental/llm-engineering-agent
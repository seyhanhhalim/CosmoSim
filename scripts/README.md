# Scripts

Batch runners and orchestration helpers for CosmoSim workflows.

- `run_generate_flows.py`, `run_generate_capacities.py`, and the competing-traffic variant coordinate multi-scenario sweeps.
- Scripts emit command logs under `data/command_logs/` for traceability.

Invoke these when you want to build large scenario suites without hand-crafting each workflow command.

## Setup and smoke test

After installing the native prerequisites listed in the main README, run:

```bash
./scripts/install.sh
./scripts/smoke_test.sh
```

The installer creates `.venv`, installs `requirements.txt`, and checks the
installed dependencies. Set `COSMOSIM_VENV` for both commands to use a different
virtual environment.

The headless smoke test generates a small two-shell constellation and runs
terminal allocation, graph generation, flow generation, and capacity generation
for Tonga. It writes workflow outputs to `data/onboarding/` and the terminal
allocation to `terminal_deployment/terminals/`.

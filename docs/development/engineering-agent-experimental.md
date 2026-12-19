# Engineering Agent research and F9 integration

See the [technical handover](../engineering-agent-handover.md) for the current implementation,
measured results, setup, risks and service boundaries. The initial prototype notes remain
available at `git show 085cc3e:docs/development/engineering-agent-experimental.md`.
The benchmark archive describes its original research checkpoint. Its historic roadmap
and test counts do not describe the integrated application.

## Shared graph

[graph.py](../../backend/app/modules/agents/engineering_agent/graph.py) compiles four sequential
LangGraph nodes. The request node trims and requires an objective. Planning runs fixed
templates by default or the [structured planner](../../backend/app/modules/agents/engineering_agent/llm_planner.py)
when explicitly selected. Deterministic checks validate the draft. Successful plans get an
in-memory mock scenario receipt. There is no simulator edge.

| Entry point | Selection and output |
| --- | --- |
| Python research caller | `create_experiment_draft(objective)` uses templates. `use_llm=True` uses the original research prompt and `ENGINEERING_LLM_MODEL`. This can incur provider charges. |
| [Standalone Explorer](../../engineering-explorer/README.md) | Separate local worker and UI, observed graph events, bounded combinations, read-only benchmarks and research JSON. No F9 persistence. |
| F9 assistant and Registry | [Server-selected configuration](f9-engineering-agent-gemini.md), strict F9 schema, [parameter registry](engineering-agent-parameter-mapping.md), [snapshot and consent](../api/engineering-agent.md). |

The model supplies a scenario, numerical sample lists, metrics and a run count.
The objective comes from the request. The F9 tool declaration restricts names to one
preferred alias per parameter plus the rejection marker. Exact known aliases and
canonical spellings resolve before duplicate detection. Unknowns fail closed.
Research invocations retain the historical schema and prompt.

## Reproducibility

Read [the archived comparison](../../backend/benchmarks/final_visualizations/final_comparison.csv)
and the [selection logic](../../backend/benchmarks/visualize_final_results.py) without
invoking the benchmark writers. Model versions and external availability can change.
The held-out evaluation is separate from repeated timed objectives. The deterministic
template may be structurally valid and miss requested constraints. Engineers must
review plausibility, proposed conditions, unit conventions and metrics. A match
score describes objective adherence only. No CARLA, ROS2, Engineering Memory retrieval,
Simulation Hub execution or persistent assistant conversation is implemented.

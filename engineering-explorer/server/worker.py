"""One spawned process per graph invocation. Only structured events leave this process."""

import logging
import os
import sys
import time

from server.failures import classify


def run_worker(pipe, objective, model):
    logging.disable(logging.CRITICAL)
    sys.stdout = sys.stderr = open(os.devnull, "w")  # noqa: SIM115 - worker lifetime
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    if model:
        os.environ["ENGINEERING_LLM_MODEL"] = model
    else:
        os.environ.pop("GOOGLE_API_KEY", None)
    os.environ.pop("GEMINI_API_KEY", None)
    node = None
    try:
        from app.modules.agents.engineering_agent.graph import engineering_agent

        state = {}
        starts = {}
        inputs = {"objective": objective, "use_llm": bool(model)}
        for task in engineering_agent.stream(inputs, stream_mode="tasks"):
            now = time.perf_counter()
            node = task["name"]
            if "input" in task:
                starts[task["id"]] = now
                pipe.send({"type": "node", "node": node, "status": "running"})
                continue
            elapsed = (now - starts.pop(task["id"])) * 1000
            failed = bool(task.get("error"))
            update = {}
            if not failed:
                result = task["result"]
                if node == "understand_request":
                    update = {"objective_length": len(result["objective"])}
                elif node == "plan_experiment":
                    state["draft"] = draft = result["draft"]
                    update = {
                        "parameters": list(draft["parameter_ranges"]),
                        "number_of_runs": draft["number_of_runs"],
                    }
                elif node == "validate_plan":
                    state["validation"] = update = result["validation"]
                elif node == "prepare_mock_scenario":
                    state["scenario"] = result["scenario"]
                    update = {"scenario": result["scenario"]}
            pipe.send(
                {
                    "type": "node",
                    "node": node,
                    "ms": elapsed,
                    "status": "failed" if failed else "completed",
                    "update": update,
                }
            )
        pipe.send({"type": "complete", "proposal": state})
    except Exception as exc:  # noqa: BLE001 - never forward raw provider errors
        category = classify(exc) if model and node == "plan_experiment" else "execution"
        pipe.send({"type": "error", "category": category})
    finally:
        pipe.close()


import json
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from app.modules.agents.engineering_agent.graph import engineering_agent

MODELS = {
    "1": "deterministic",
    "2": "gemini-3.1-flash-lite",
    "3": "gemini-3.5-flash-lite",
}

OUTPUT_DIR = Path(__file__).parent / "demo_outputs"


def main():
    print("=" * 60)
    print("TwinLab AI - Engineering Agent Interactive Demo")
    print("=" * 60)

    print("\nSelect planning mode:")
    print("1. Deterministic Baseline")
    print("2. Gemini 3.1 Flash Lite")
    print("3. Gemini 3.5 Flash Lite")

    choice = input("\nSelect model: ").strip()

    if choice not in MODELS:
        print("Invalid model selection.")
        return

    model = MODELS[choice]
    use_llm = choice != "1"

    if use_llm:
        if not os.getenv("GOOGLE_API_KEY"):
            print("Google API key is not configured.")
            return

        os.environ["ENGINEERING_LLM_MODEL"] = model

    objective = input("\nEnter your engineering objective:\n> ").strip()

    if not objective:
        print("Please enter a valid objective.")
        return

    print(f"\nSelected model: {model}")
    print("\nExecuting LangGraph workflow...")
    print("-" * 60)

    state = {
        "objective": objective,
        "use_llm": use_llm,
    }

    trace = []
    start = perf_counter()

    try:
        for event in engineering_agent.stream(
            state,
            stream_mode="updates",
        ):
            for node, update in event.items():
                if isinstance(update, dict):
                    state.update(update)

                elapsed = round(perf_counter() - start, 4)

                trace.append({
                    "node": node,
                    "elapsed_seconds": elapsed,
                })

                print(
                    f"[COMPLETED] {node} | "
                    f"Elapsed: {elapsed:.3f}s",
                    flush=True,
                )

    except Exception as error:
        print(f"\nExecution failed: {type(error).__name__}")
        return

    elapsed = round(perf_counter() - start, 4)

    draft = state.get("draft", {})
    validation = state.get("validation", {})

    print("\nGENERATED EXPERIMENT")
    print("-" * 60)
    print(json.dumps(draft, indent=2))

    print("\nVALIDATION")
    print("-" * 60)
    print(json.dumps(validation, indent=2))

    print("\nEXECUTION SUMMARY")
    print("-" * 60)
    print(f"Model: {model}")
    print(f"Valid: {validation.get('valid', False)}")
    print(f"Response time: {elapsed:.3f} seconds")
    print(f"Planned runs: {draft.get('number_of_runs', 0)}")

    output = {
        "model": model,
        "response_time_seconds": elapsed,
        "execution_trace": trace,
        "result": state,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_file = OUTPUT_DIR / f"experiment_{uuid4().hex[:10]}.json"

    output_file.write_text(
        json.dumps(output, indent=2),
        encoding="utf-8",
    )

    print(f"\nResult saved to:\n{output_file}")
    print("\nExperiment proposal only. No simulation was executed.")


if __name__ == "__main__":
    main()

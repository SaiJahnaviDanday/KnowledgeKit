import json
import importlib.util
import asyncio
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI

ROOT = Path(__file__).parent.parent
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(ROOT / ".env")

from AgenticRAG import run_agentic_retrieval

METRICS_PATH = ROOT / "evaluation" / "evaluation.py"
metrics_spec = importlib.util.spec_from_file_location("evaluation_metrics", METRICS_PATH)
metrics_module = importlib.util.module_from_spec(metrics_spec)
metrics_spec.loader.exec_module(metrics_module)
evaluate_case = metrics_module.evaluate_case


CASES_PATH = ROOT / "evaluation" / "questions.json"
REPORT_PATH = ROOT / "evaluation" / "latest_report.json"


async def generate_answer(question, context):
    client = AsyncOpenAI(
        base_url=os.getenv("Global_API_URL"),
        api_key=os.getenv("Global_API_KEY"),
    )
    model = os.getenv("Global_API_MODEL")
    prompt_context = context or "No relevant context was retrieved."
    started_at = time.perf_counter()
    first_token_at = None
    response = await client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "Answer only from the provided context. If the context does not "
                    "support an answer, say I don't know. Include source names when "
                    "making factual claims."
                ),
            },
            {
                "role": "user",
                "content": f"Question:\n{question}\n\nContext:\n{prompt_context}",
            },
        ],
        stream=True,
    )

    answer_parts = []
    async for chunk in response:
        content = chunk.choices[0].delta.content
        if content:
            if first_token_at is None:
                first_token_at = time.perf_counter()
            answer_parts.append(content)

    finished_at = time.perf_counter()
    return {
        "answer": "".join(answer_parts),
        "ttft_ms": (
            (first_token_at - started_at) * 1000 if first_token_at else None
        ),
        "total_ms": (finished_at - started_at) * 1000,
    }


async def main():
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    reports = []

    for case in cases:
        print(f"Evaluating {case['id']}...")
        result = await run_agentic_retrieval(case["question"], max_steps=4)
        answer_result = await generate_answer(
            case["question"], result.get("context", "")
        )
        result["answer"] = answer_result["answer"]
        result["ttft_ms"] = answer_result["ttft_ms"]
        result["total_ms"] = answer_result["total_ms"]
        report = evaluate_case(case, result)
        report["answer_text"] = result["answer"]
        reports.append(report)
        print(json.dumps(report, indent=2))

    REPORT_PATH.write_text(json.dumps(reports, indent=2), encoding="utf-8")
    print(f"Saved evaluation report to {REPORT_PATH}")


if __name__ == "__main__":
    asyncio.run(main())

"""Small development check of English topic routing, independent of the incident verdict."""

import json
from pathlib import Path

from hellix.companion import classify

QUESTIONS = {
    "start_monitoring": ["Where do I begin monitoring?", "Help me start my first scan"],
    "capture_scope": ["Can you read encrypted pages?", "Which sites can Hellix see?"],
    "storage_privacy": ["Is anything stored on my computer?", "Can I delete a saved session?"],
    "simulation": ["Is the demo real?", "Can I try an example investigation?"],
    "summary": ["Did I get hacked today?", "Summarize the findings for me"],
    "simple": ["Please put that in plain English", "Explain this to a beginner"],
    "evidence": ["How can you prove that?", "Which records back up the conclusion?"],
    "missing_sources": [
        "Would removing the ledger change the result?",
        "How would missing evidence affect things?",
    ],
    "technical": ["Explain your pipeline to an engineer", "Which models did you run?"],
    "rules": ["What triggered those rules?", "List the detections"],
    "next_steps": ["How should I fix the problem?", "What do you recommend I do next?"],
    "traffic": ["Tell me the number of packets", "Were any connections dropped?"],
    "unknown": [
        "Give me tomorrow's weather forecast",
        "Recommend a film",
        "Compute 15 plus 12",
        "Tell me a fun fact about turtles",
    ],
}

if __name__ == "__main__":
    rows = [
        {"question": q, "expected": topic, "predicted": classify(q)}
        for topic, questions in QUESTIONS.items()
        for q in questions
    ]
    errors = [r for r in rows if r["expected"] != r["predicted"]]
    result = {
        "set": "English developer prompts, no production accuracy claim",
        "correct": len(rows) - len(errors),
        "total": len(rows),
        "rows": rows,
    }
    (Path(__file__).resolve().parents[1] / "docs/assistant-023-results.json").write_bytes(
        (json.dumps(result, indent=2) + "\n").encode()
    )
    print(result["correct"], "of", len(rows))
    for row in errors:
        print(row)

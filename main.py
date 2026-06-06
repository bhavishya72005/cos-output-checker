from fastapi import FastAPI
from pydantic import BaseModel
from checkers import run_all_checks

app = FastAPI(
    title="COS Output Checker",
    description="A miniature output checker that flags suspicious AI-generated text.",
    version="1.0.0",
)


class TextInput(BaseModel):
    text: str


@app.post("/check")
def check_text(payload: TextInput):
    """
    Accepts a piece of AI-generated text and returns a structured verdict
    on whether it can be trusted.
    """
    results = run_all_checks(payload.text)

    fired = [r for r in results if r["fired"]]
    total = len(results)
    fired_count = len(fired)

    if fired_count == 0:
        verdict = "clean"
    elif fired_count <= 1:
        verdict = "review"
    else:
        verdict = "suspicious"

    return {
        "verdict": verdict,
        "checks": [
            {
                "check": r["check"],
                "fired": r["fired"],
                "reason": r["reason"],
            }
            for r in results
        ],
        "summary": f"{fired_count}/{total} checks fired.",
    }


@app.get("/health")
def health():
    return {"status": "ok"}
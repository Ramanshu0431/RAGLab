import json
import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from pydantic import BaseModel
from google.genai import types  # add at the top of api.py
import re
from chat_stage.ask import ask_general

from chunk_stage.store import query_chunks
from eval_stage.bench import evaluate_strategy

load_dotenv()

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

SHORT_PROMPT = """You are a strict study assistant for IITM BS notes.
Answer the user's question using ONLY the provided context chunks.
- Keep the answer short and concise (2-4 lines max).
- Cite sources inline using [source_pdf, p.X] format.
- - If the context only contains the question without its explicit solution or answer key, reply exactly: "Not found in your notes."
- Do not make up formulas, facts, or outside information.
"""

FULL_PROMPT = """You are a strict study assistant for IITM BS notes.
Answer the user's question using ONLY the provided context chunks.
- Explain step-by-step and preserve all reasoning/derivations present in the notes.
- Cite sources inline using [source_pdf, p.X] format.
- If the context only contains the question without its explicit solution or answer key, reply exactly: "Not found in your notes."
- Do not make up formulas, facts, or outside information.
"""

app = FastAPI(title="RAGLab API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    query: str
    strategy: str = "question"
    top_k: int = 3
    full: bool = False


class FallbackRequest(BaseModel):
    query: str
    full: bool = False


def build_prompt(query: str, results: list[dict]) -> str:
    blocks = []
    for i, r in enumerate(results, start=1):
        meta = r["metadata"]
        blocks.append(
            f"[{i}] Source: {meta.get('source_pdf', 'unknown')} | Page {meta.get('page', '?')}\n{r['text']}"
        )
    return f"Context:\n" + "\n\n---\n\n".join(blocks) + f"\n\nQuestion: {query}"


@app.get("/health")
def health():
    return {"status": "ok", "model": DEFAULT_MODEL}


@app.post("/api/ask")
def ask(req: AskRequest):
    collection_name = f"raglab__{req.strategy}"
    results = query_chunks(collection_name=collection_name, query=req.query, top_k=req.top_k)

    if not results:
        return {"answer": "Not found in your notes.", "not_found": True, "sources": []}

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    system_prompt = FULL_PROMPT if req.full else SHORT_PROMPT
    prompt = build_prompt(req.query, results)

    response = client.models.generate_content(
        model=DEFAULT_MODEL,
        contents=[system_prompt, prompt],
    )
    answer = response.text.strip()
    # answer_found = "not found in your notes" not in results["answer"].lower()
    answer_found = "not found in your notes" not in answer.lower()


    sources = [
        {
            "rank": i,
            "score": round(r.get("score", 0.0), 4),
            "source_pdf": r["metadata"].get("source_pdf", "?"),
            "page": r["metadata"].get("page", "?"),
            "ocr_method": r["metadata"].get("ocr_method", "?"),
            "snippet": r["text"][:220],
        }
        for i, r in enumerate(results, start=1)
    ]

    return {
        "answer": answer,
        "not_found": answer == "Not found in your notes.",
        "sources": sources,
        "answer_found": answer_found,
    }

class GeneralAskRequest(BaseModel):
    question: str
    pdf_context: str = ""
    detailed: bool = False


@app.post("/api/ask-general")
def api_ask_general(req: GeneralAskRequest):
    answer = ask_general(
        question=req.question,
        pdf_context=req.pdf_context,
        detailed=req.detailed,
    )
    return {
        "answer": answer,
        "source_mode": "general_ai",
    }


@app.post("/api/fallback")
def fallback(req: FallbackRequest):
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    style = "Explain step-by-step." if req.full else "Answer concisely in 2-4 lines."
    response = client.models.generate_content(
        model=DEFAULT_MODEL,
        contents=[f"{style}\n\nQuestion: {req.query}"],
    )
    return {"answer": response.text.strip()}


@app.get("/api/bench")
def bench(top_k: int = 3):
    questions = json.loads(Path("eval_stage/questions.json").read_text())
    strategies = ["page", "fixed", "heading", "question"]
    return {
        "top_k": top_k,
        "results": [evaluate_strategy(s, questions, top_k=top_k) for s in strategies],
    }


class ExplainRequest(BaseModel):
    solution: str
    question: str
    mode: str = "pdf"  # "pdf" or "general"
    strategy: str = "question"
    top_k: int = 3


class RoadmapRequest(BaseModel):
    topic: str
    strategy: str = "heading"
    top_k: int = 4


@app.post("/api/explain")
def explain(req: ExplainRequest):
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

    if req.mode == "pdf":
        collection_name = f"raglab__{req.strategy}"
        results = query_chunks(collection_name=collection_name, query=req.question, top_k=req.top_k)
        context = "\n\n---\n\n".join(
            f"Source: {r['metadata'].get('source_pdf', '?')} | Page {r['metadata'].get('page', '?')}\n{r['text']}"
            for r in results
        )
        prompt = f"""You are a helpful IITM BS study tutor.
The student did not understand part of this solution:
{req.solution}

Relevant excerpts from their PDFs:
{context}

Student's doubt: {req.question}

Explain clearly in simple words using ONLY the PDF excerpts above. Cite [source_pdf, p.X] where relevant. If the PDFs don't explain this specific doubt, say: "Not found in your notes." """
    else:
        prompt = f"""You are a helpful IITM BS study tutor.
The student did not understand part of this solution:
{req.solution}

Student's doubt: {req.question}

Explain clearly from first principles in simple language (use an intuitive analogy if helpful). Keep it concise."""

    response = client.models.generate_content(model=DEFAULT_MODEL, contents=[prompt])
    return {"explanation": response.text.strip(), "mode": req.mode}


@app.post("/api/roadmap")
def roadmap(req: RoadmapRequest):
    collection_name = f"raglab__{req.strategy}"
    results = query_chunks(collection_name=collection_name, query=req.topic, top_k=req.top_k)
    context = "\n\n---\n\n".join(
        f"Source: {r['metadata'].get('source_pdf', '?')} | Page {r['metadata'].get('page', '?')}\n{r['text']}"
        for r in results
    )

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    prompt = f"""Break the topic "{req.topic}" into a logical 4-step study plan based on these notes.
Return ONLY a valid JSON array of objects with keys "step" (number), "title" (short string), and "summary" (2-3 concise lines teaching that step, using LaTeX where helpful).
No markdown code fences, just the raw JSON array.

Notes:
{context}"""

    # response = client.models.generate_content(model=DEFAULT_MODEL, contents=[prompt])
    # raw = response.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    # try:
    #     steps = json.loads(raw)
    # except Exception:
    #     steps = [{"step": 1, "title": req.topic, "summary": raw}]
    # return {"topic": req.topic, "steps": steps}

    response = client.models.generate_content(
        model=DEFAULT_MODEL,
        contents=[prompt],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
        ),
    )
    # try:
    #     steps = json.loads(response.text)
    # except Exception:
    #     steps = [{"step": 1, "title": req.topic, "summary": response.text}]
    # return {"topic": req.topic, "steps": steps}
    raw = response.text.strip()
    try:
        steps = json.loads(raw)
    except json.JSONDecodeError:
        # Escape stray LaTeX backslashes (\frac, \sum, \min, etc.) so JSON parses cleanly
        fixed = re.sub(r'\\(?!["\\/bfnrtu])', r'\\\\', raw)
        try:
            steps = json.loads(fixed)
        except Exception:
            steps = [{"step": 1, "title": req.topic, "summary": raw}]
    return {"topic": req.topic, "steps": steps}
import argparse
import os
from dotenv import load_dotenv
from google import genai

from chunk_stage.store import query_chunks

load_dotenv()

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

SHORT_PROMPT = """You are a strict study assistant for IITM BS notes.
Answer the user's question using ONLY the provided context chunks.
- Keep the answer short and concise (2-4 lines max).
- Cite sources inline using [source_pdf, p.X] format.
- - If the answer is not in the context chunks (or if only the question appears without its solution), reply exactly: "Not found in your notes."
- Do not make up formulas, facts, or outside information.
"""

FULL_PROMPT = """You are a strict study assistant for IITM BS notes.
Answer the user's question using ONLY the provided context chunks.
- Explain step-by-step and preserve all reasoning/derivations present in the notes.
- Cite sources inline using [source_pdf, p.X] format.
- - If the answer is not in the context chunks (or if only the question appears without its solution), reply exactly: "Not found in your notes."
- Do not make up formulas, facts, or outside information.
"""


def build_prompt(query: str, results: list[dict]) -> str:
    context_blocks = []
    for i, r in enumerate(results, start=1):
        meta = r["metadata"]
        src = meta.get("source_pdf", "unknown")
        page = meta.get("page", "?")
        context_blocks.append(f"[{i}] Source: {src} | Page {page}\n{r['text']}")
    context = "\n\n---\n\n".join(context_blocks)
    return f"Context:\n{context}\n\nQuestion: {query}"


def ask_notes(
    query: str,
    strategy: str = "question",
    top_k: int = 3,
    model: str = DEFAULT_MODEL,
    full: bool = False,
) -> None:
    collection_name = f"raglab__{strategy}"
    results = query_chunks(collection_name=collection_name, query=query, top_k=top_k)

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    system_prompt = FULL_PROMPT if full else SHORT_PROMPT

    if results:
        prompt = build_prompt(query, results)
        response = client.models.generate_content(
            model=model,
            contents=[system_prompt, prompt],
        )
        answer = response.text.strip()
    else:
        answer = "Not found in your notes."

    print("\n=== Answer ===")
    print(answer)

    if results:
        print("\n=== Sources Retrieved ===")
        for i, r in enumerate(results, start=1):
            meta = r["metadata"]
            score = r.get("score", 0.0)
            print(
                f"  #{i}  score={score:.4f}  {meta.get('source_pdf', '?')}  "
                f"page={meta.get('page', '?')}  ({meta.get('ocr_method', '?')})"
            )

    # Interactive fallback only when missing from notes (saves API calls)
    if answer == "Not found in your notes.":
        choice = input("\nNot in your notes. Answer using general knowledge? [y/N]: ").strip().lower()
        if choice == "y":
            style = "Explain step-by-step." if full else "Answer concisely in 2-4 lines."
            fb = client.models.generate_content(
                model=model,
                contents=[f"{style}\n\nQuestion: {query}"],
            )
            print("\n=== General Knowledge (not from your notes) ===")
            print(fb.text.strip())

def ask_general(question: str, pdf_context: str = "", detailed: bool = False, model: str = DEFAULT_MODEL) -> str:
    """Answer a question using Gemini's general knowledge when not found in PDFs."""
    client = genai.Client()
    depth = (
        "Give a clear, full step-by-step solution with LaTeX math."
        if detailed
        else "Give a concise, clear answer with LaTeX math."
    )
    prompt = f"""You are a helpful AI tutor for IITM BS notes.
The student's PDF notes did not contain the solution.
{depth}

Student Question: {question}
"""
    if pdf_context:
        prompt += f"\nRelevant snippet/question from the student's PDF:\n{pdf_context}\n"

    response = client.models.generate_content(model=model, contents=prompt)
    return (response.text or "").strip()

def main() -> None:
    parser = argparse.ArgumentParser(description="Ask questions over indexed RAGLab notes.")
    parser.add_argument("--query", required=True, help="Question to ask")
    parser.add_argument("--strategy", default="question", help="Chunking strategy (page, fixed, heading, question)")
    parser.add_argument("--top-k", type=int, default=3, help="Number of chunks to retrieve")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Gemini model name")
    parser.add_argument("--full", action="store_true", help="Show full step-by-step explanation")
    args = parser.parse_args()

    ask_notes(
        query=args.query,
        strategy=args.strategy,
        top_k=args.top_k,
        model=args.model,
        full=args.full,
    )



if __name__ == "__main__":
    main()
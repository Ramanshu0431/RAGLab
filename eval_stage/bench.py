import argparse
import json
from pathlib import Path

from chunk_stage.store import query_chunks


def evaluate_strategy(strategy: str, questions: list[dict], top_k: int = 3) -> dict:
    collection_name = f"raglab__{strategy}"
    hit1 = 0
    hitk = 0
    rr_sum = 0.0

    for q in questions:
        results = query_chunks(
            collection_name=collection_name,
            query=q["query"],
            top_k=top_k,
        )
        rank = None
        for idx, r in enumerate(results, start=1):
            meta = r["metadata"]
            if (
                meta.get("source_pdf") == q["expected_pdf"]
                and int(meta.get("page", -1)) == int(q["expected_page"])
            ):
                rank = idx
                break

        if rank == 1:
            hit1 += 1
        if rank is not None:
            hitk += 1
            rr_sum += 1.0 / rank

    n = len(questions)
    return {
        "strategy": strategy,
        "n": n,
        "hit1": hit1 / n if n else 0.0,
        "hitk": hitk / n if n else 0.0,
        "mrr": rr_sum / n if n else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark RAGLab retrieval across chunking strategies.")
    parser.add_argument("--questions", default="eval_stage/questions.json", help="Path to JSON test set")
    parser.add_argument("--strategies", default="page,fixed,heading,question", help="Comma-separated strategies")
    parser.add_argument("--top-k", type=int, default=3, help="Cutoff k for Hit@k and MRR")
    args = parser.parse_args()

    questions = json.loads(Path(args.questions).read_text())
    strategies = [s.strip() for s in args.strategies.split(",") if s.strip()]

    print(f"\n| Strategy | Hit@1 | Hit@{args.top_k} | MRR | Queries |")
    print("| :--- | ---: | ---: | ---: | ---: |")
    for s in strategies:
        res = evaluate_strategy(s, questions, top_k=args.top_k)
        print(
            f"| {res['strategy']} | {res['hit1']*100:.1f}% | "
            f"{res['hitk']*100:.1f}% | {res['mrr']:.3f} | {res['n']} |"
        )


if __name__ == "__main__":
    main()
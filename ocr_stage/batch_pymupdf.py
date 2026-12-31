import argparse
from pathlib import Path
import pymupdf  # fitz


def extract_pdf_to_md(pdf_path: Path) -> str:
    doc = pymupdf.open(pdf_path)
    chunks = []
    try:
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text", sort=True).strip()
            chunks.append(f"<!-- page {page_num + 1} -->\n{text}\n")
    finally:
        doc.close()
    return "\n".join(chunks)


def main():
    parser = argparse.ArgumentParser(description="Batch extract typed PDFs to cached Markdown via PyMuPDF.")
    parser.add_argument("--input-dir", required=True, help="Input folder containing PDFs")
    parser.add_argument("--output-dir", default="output/mlf", help="Output root directory (default: output/mlf)")
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    pdfs = sorted(input_dir.rglob("*.pdf"))

    if not pdfs:
        print(f"No PDFs found in {input_dir}")
        return

    print(f"Found {len(pdfs)} PDFs in {input_dir}")
    folder_name = input_dir.name

    for i, pdf_path in enumerate(pdfs, 1):
        rel = pdf_path.relative_to(input_dir)
        out_file = output_dir / folder_name / rel.with_suffix(".md")
        out_file.parent.mkdir(parents=True, exist_ok=True)

        if out_file.exists() and out_file.stat().st_size > 0:
            print(f"[{i}/{len(pdfs)}] SKIP (cached): {rel}")
            continue

        print(f"[{i}/{len(pdfs)}] Extracting: {rel} ...", end=" ", flush=True)
        md_text = extract_pdf_to_md(pdf_path)
        out_file.write_text(md_text, encoding="utf-8")
        print(f"DONE ({len(md_text)} chars)")


if __name__ == "__main__":
    main()
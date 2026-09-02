import pdfplumber
import os
from pathlib import Path
import re

DOCUMENTS_DIR = Path(__file__).parent.parent / "documents"

def extract_pdf_to_text(pdf_path):
    full_text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:  # Some pages might be empty
                full_text += text + "\n"
    base_name = os.path.splitext(pdf_path)[0]  # Removes extension
    output_txt_path = base_name + ".txt"
    with open(output_txt_path, "w", encoding="utf-8") as f:
        f.write(full_text)
    
    print(f"Extracted {len(full_text)} characters to {output_txt_path}")
    return full_text


def chunk_text(text, chunk_size, chunk_overlap):
    chunk=[]
    start=0
    while start < len(text):
        end = start + chunk_size
        chunk.append(text[start:end])
        start += chunk_size - chunk_overlap
        #print(chunk[-1])  # Print the last chunk for debugging
    return chunk


def parse_books_text(text):
    lines = [line.strip() for line in text.splitlines()]
    records = []
    current = []

    def is_book_title(line):
        # Supports both "Title - Author" records and numbered book lists.
        if re.match(r"^\d+\.\s+\S+", line):
            return True
        return (
            len(line) <= 100
            and "." not in line
            and bool(re.search(r"\s(?:[\u2014\u2013\ufffd])\s+\S+", line))
        )

    def flush_current():
        if current:
            records.append("\n".join(current).strip())
            current.clear()

    for line in lines:
        if not line:
            continue

        if is_book_title(line):
            flush_current()
        elif not current:
            # Ignore the list introduction before the first book title.
            continue

        current.append(line)

        if line.lower().startswith("get on amazon"):
            flush_current()

    flush_current()
    return [record for record in records if record]


def build_book_chunk(record_text):
    lines = [line.strip() for line in record_text.splitlines() if line.strip()]
    if not lines:
        return None

    title = lines[0]
    author = ""
    summary_lines = []
    year = ""
    price = ""
    extra_lines = []

    for line in lines[1:]:
        lowered = line.lower()
        if lowered.startswith("author:"):
            author = line.split(":", 1)[1].strip()
        elif lowered.startswith("summary:"):
            summary_lines.append(line.split(":", 1)[1].strip())
        elif lowered.startswith("year:"):
            year = line.split(":", 1)[1].strip()
        elif lowered.startswith("price:"):
            price = line.split(":", 1)[1].strip()
        elif lowered.startswith("pages:"):
            extra_lines.append(line)
        elif lowered.startswith("get on amazon"):
            continue
        else:
            summary_lines.append(line)

    summary = " ".join(summary_lines).strip()
    parts = [f"Title: {title}"]
    if author:
        parts.append(f"Author: {author}")
    if year:
        parts.append(f"Year: {year}")
    if price:
        parts.append(f"Price: {price}")
    if summary:
        parts.append(f"Summary: {summary}")
    if extra_lines:
        parts.extend(extra_lines)

    return "\n".join(parts).strip()


def chunk_books_text(text):
    records = parse_books_text(text)
    chunks = []

    for record in records:
        chunk = build_book_chunk(record)
        if chunk:
            chunks.append(chunk)

    return chunks

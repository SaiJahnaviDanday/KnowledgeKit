import pdfplumber
import os
from pathlib import Path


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


def chunk_text(txt_name, chunk_size, chunk_overlap):
    file_path = Path(__file__).parent.parent / "documents" / txt_name
    with open(file_path, "r", encoding="utf-8") as f:
        text = f.read()
    chunk=[]
    start=0
    while start < len(text):
        end = start + chunk_size
        chunk.append(text[start:end])
        start += chunk_size - chunk_overlap
        #print(chunk[-1])  # Print the last chunk for debugging
    return chunk

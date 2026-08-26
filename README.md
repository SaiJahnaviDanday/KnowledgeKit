# KnowledgeKit

KnowledgeKit is a local Retrieval-Augmented Generation (RAG) app for chatting with your own documents.

It has two main parts:

- a Python backend that indexes documents, stores embeddings in Chroma, and serves chat requests
- a lightweight frontend that lets you ask questions in the browser

## What it does

- Reads documents from the `Documents/` folder
- Splits text into chunks
- Creates embeddings for each chunk
- Stores chunk data in a local Chroma database
- Retrieves relevant context for a user query
- Sends the query and context to an OpenAI-compatible chat endpoint

## Project Structure

- `backend/indexing.py` - scans documents and builds the vector index
- `backend/server.py` - local HTTP server for the browser UI and `/chat` API
- `backend/messages.py` - chat orchestration and retrieval-aware prompting
- `backend/Retrieval.py` - context search over the indexed chunks
- `backend/Chunking.py` - document splitting and PDF text extraction
- `backend/Embedding.py` - embedding generation
- `backend/Chromadb.py` - Chroma storage helpers
- `frontend/` - browser UI
- `Documents/` - source files to index
- `chroma_db/` - local persistent vector store

## Requirements

The code uses:

- Python 3.10+
- `openai`
- `python-dotenv`
- `chromadb`
- a PDF/text extraction dependency used by `backend/Chunking.py`

If you want a simple starting point, install the packages used by the backend with:

```bash
pip install openai python-dotenv chromadb
```

If `backend/Chunking.py` uses a PDF parser such as `pymupdf`, `pdfplumber`, or `pypdf`, install that too.

## Environment Variables

Create a `.env` file in the project root with the model and API settings used by `backend/messages.py`:

```env
Global_API_MODEL=your-model-name
Global_API_URL=https://your-openai-compatible-endpoint/v1
Global_API_KEY=your-api-key
```

## How to Run

### 1. Install dependencies

```bash
pip install openai python-dotenv chromadb
```

### 2. Add documents

Put `.pdf` or `.txt` files into the `Documents/` folder.

### 3. Build the index

Run:

```bash
python backend/indexing.py
```

This reads every supported file in `Documents/` and writes vectors into `chroma_db/`.

### 4. Start the server

Run:

```bash
python backend/server.py
```

Then open:

```text
http://127.0.0.1:8000
```

## Chat Flow

1. You type a message in the browser UI.
2. The frontend sends it to `POST /chat`.
3. The backend optionally retrieves document context.
4. The message and context are sent to the configured model.
5. The response is returned to the browser.

Greeting-style prompts such as `hi` or `hello` skip retrieval and go straight to the model.

## Notes

- `.env` is ignored by Git, so secrets stay local.
- `chroma_db/` is a local cache of the indexed knowledge base.
- If you update the documents, rerun `backend/indexing.py` to rebuild the index.

## Example Use

Ask things like:

- "Summarize the main idea of the document"
- "What does the guide say about RAG?"
- "List the steps for setting up the system"

### Result section





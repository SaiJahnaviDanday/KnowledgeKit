# KnowledgeKit

KnowledgeKit is a local Retrieval-Augmented Generation (RAG) app for chatting with your own documents.

It combines:

- document indexing
- semantic search
- keyword search
- context optimization
- structured chunking for book data
- lightweight concept-graph retrieval
- web search retrieval
- response timing metrics

## Overview

The project has two main parts:

- a Python backend that indexes documents, stores embeddings in Chroma, and serves chat requests
- a lightweight browser frontend for asking questions and viewing responses

## What The System Does

- Reads documents from the `Documents/` folder
- Splits plain text and PDF content into chunks
- Uses structured chunking for `Books.txt`
- Creates embeddings for indexed chunks
- Stores chunks and metadata in a local Chroma database
- Retrieves relevant context using keyword search first, then semantic search as fallback
- Uses source-aware retrieval for book-only and mixed book/document questions
- Uses a lightweight concept graph for research and relationship-oriented questions
- Retrieves web results when the user explicitly requests current or online information
- Filters and deduplicates retrieved context before sending it to the model
- Measures time to first token and full response time

## Implementation Details

### Indexing

The indexing pipeline is implemented in [`backend/indexing.py`](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/backend/indexing.py).

It works like this:

1. Iterate through files in `Documents/`
2. Read `.pdf` and `.txt` files
3. Use fixed-size chunking for general plain text
4. Use structured record-based chunking for `Books.txt`
5. Generate embeddings for every chunk
6. Store the chunk text, embedding, and metadata in Chroma

For `Books.txt`, the code preserves fields such as:

- title
- author
- year
- chunk mode

This avoids splitting book records in the middle of structured fields.

### Retrieval

The retrieval pipeline is implemented in [`backend/Retrieval.py`](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/backend/Retrieval.py).

It uses two stages:

1. Keyword search
   - tokenizes the query
   - scans stored chunks for exact whole-word matches
   - returns matching chunks first

2. Semantic search fallback
   - creates an embedding for the query
   - searches Chroma for similar chunks
   - filters weak matches using a distance threshold
   - removes duplicate chunks
   - keeps only the strongest context passages

This hybrid retrieval approach helps when:

- the query contains a book title or author name
- the user wants exact terminology
- the semantic search alone returns too much irrelevant context

### GraphRAG

The lightweight GraphRAG prototype is implemented in [`backend/GraphRAG.py`](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/backend/GraphRAG.py).

During indexing, it creates a local graph containing:

- document nodes
- chunk nodes
- recognized concept nodes such as LLM, Transformer, LoRA, RAG, RLHF, reasoning, and hallucination
- `part_of` edges from chunks to documents
- `mentions` edges from chunks to concepts

The graph is saved as `graph_store.json`. For research or relationship questions, the application finds chunks connected to the concepts in the query and combines them with semantic retrieval.

Example:

```text
Tell me how LLMs improved from research articles.
```

This retrieves concept-linked chunks and supporting passages from the indexed research documents.

This is a controlled-vocabulary concept graph, not a full automatic knowledge graph. It does not yet extract arbitrary paper-to-paper, author-to-paper, or model-to-dataset relationships.

### Web Search

Web retrieval is implemented in [`backend/Retrieval.py`](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/backend/Retrieval.py) and called by [`backend/messages.py`](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/backend/messages.py).

Prompts containing explicit web intent, such as `search`, `latest`, `news`, `internet`, or `browse`, are sent to DuckDuckGo retrieval. Search results are formatted with a title, URL, and snippet before being added to the LLM context.

Example:

```text
Search the web about Harness Engineering.
```

Web search is separate from local document retrieval. It is useful when the required information is not in `Documents/` or may have changed recently.

### Prompting

The chat orchestration is implemented in [`backend/messages.py`](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/backend/messages.py).

It:

- appends the user message to the conversation
- retrieves optimized context when needed
- skips retrieval for simple greeting-like prompts
- sends the final prompt to the configured OpenAI-compatible endpoint
- records:
  - time to first token
  - full response time

### Serving The UI

The local server is implemented in [`backend/server.py`](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/backend/server.py).

It:

- serves the frontend files
- exposes a `POST /chat` endpoint
- returns the assistant reply plus timing metadata

### Frontend

The browser UI lives in `frontend/`.

It provides:

- a simple chat box
- a response area
- display of the reply
- display of TTFT and full response timing

## Project Structure

- `backend/indexing.py` - builds the vector index
- `backend/server.py` - local HTTP server and chat endpoint
- `backend/messages.py` - chat orchestration and timing
- `backend/Retrieval.py` - keyword + semantic retrieval
- `backend/GraphRAG.py` - concept graph construction and graph retrieval
- `backend/Chunking.py` - plain-text chunking, PDF extraction, structured book chunking
- `backend/Embedding.py` - embedding generation
- `backend/Chromadb.py` - Chroma storage helpers
- `frontend/` - browser UI
- `Documents/` - source files to index
- `chroma_db/` - local persistent vector store
- `graph_store.json` - local persistent concept graph

## Requirements

The code uses:

- Python 3.10+
- `chromadb`
- `ollama`
- `openai`
- `pdfplumber`
- `python-dotenv`

Install dependencies with:

```bash
pip install -r requirements.txt
```

## Environment Variables

Create a `.env` file in the project root with:

```env
Global_API_MODEL=your-model-name
Global_API_URL=https://your-openai-compatible-endpoint/v1
Global_API_KEY=your-api-key
```

## How To Run

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Add documents

Put `.pdf` or `.txt` files into the `Documents/` folder.

### 3. Build the index

```bash
python backend/indexing.py
```

This creates or updates the local Chroma index in `chroma_db/` and rebuilds `graph_store.json`.

### 4. Start the server

```bash
python backend/server.py
```

Then open:

```text
http://127.0.0.1:8000
```

## Notes

- `.env` is ignored by Git so secrets stay local.
- Re-running indexing without clearing the database can add duplicate chunks, because Chroma stores new IDs each time.
- If you update documents, chunking rules, or the concept vocabulary, rerun indexing so both the structured chunks and graph are rebuilt.
- Graph lookup is lightweight because it uses a local JSON graph. Overall response time can still be dominated by embeddings, web requests, and LLM generation.

## Example Use

Try questions like:

- "What does the book say about AI containment?"
- "Find books by Yuval Noah Harari"
- "Summarize the main idea of The Coming Wave"
- "What is the year of the latest book?"
- "Tell me how LLMs improved from research articles."
- "Search the web about Harness Engineering."

## Related Documents

- [NaiveRAG.md](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/NaiveRAG.md)
- [Adv+HybridRAG.md](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/Adv+HybridRAG.md)
- [GraphRAG+Websearch.md](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/GraphRAG%2BWebsearch.md)

# KnowledgeKit

KnowledgeKit is a document-grounded chat application that combines hybrid RAG, lightweight concept-graph retrieval, web search, and bounded Agentic RAG.

It is designed for questions over local PDFs and text files, including LLM research papers, technical guides, and structured book data.

## Capabilities

- PDF and TXT document indexing.
- Fixed-size chunking for general documents.
- Structured record chunking for `Books.txt`.
- ChromaDB vector storage and semantic retrieval.
- Whole-word keyword retrieval for exact terminology.
- Relevance filtering and duplicate removal.
- Source-aware retrieval for book-only and mixed queries.
- Lightweight concept-graph retrieval for research questions.
- DuckDuckGo web retrieval for explicit online searches.
- Bounded Agentic RAG for complex multi-source questions.
- TTFT and full-response timing.
- Retrieval and agent evaluation metrics.

## Architecture

```text
Documents/
    |
    v
Extraction and chunking
    |
    +--> ChromaDB: chunks, embeddings, metadata
    |
    +--> graph_store.json: document, chunk, and concept graph

User query
    |
    v
Query routing
    |
    +--> Keyword + semantic retrieval
    +--> Books.txt filtered retrieval
    +--> GraphRAG + semantic retrieval
    +--> Web search
    +--> Agentic multi-step retrieval
    |
    v
Filtered context
    |
    v
OpenAI-compatible LLM endpoint
    |
    v
Answer, citations, TTFT, and total response time
```

## Retrieval Modes

### Hybrid RAG

`backend/Retrieval.py` first attempts whole-word keyword retrieval. It ranks chunks by keyword overlap. If that does not provide context, it uses semantic search through ChromaDB, filters weak distances, removes duplicate chunks, and returns the strongest passages.

### Book Retrieval

Queries that directly request books are filtered to `Books.txt`. This prevents a technically similar PDF from replacing book recommendations.

Mixed questions, such as:

```text
Tell me about LLMs and suggest books related to LLMs.
```

retrieve general explanatory context and book context separately.

### GraphRAG

`backend/GraphRAG.py` builds a local concept graph during indexing. The current graph contains:

- document nodes
- chunk nodes
- controlled-vocabulary concept nodes
- `part_of` edges from chunks to documents
- `mentions` edges from chunks to concepts

Recognized concepts include LLMs, Transformers, LoRA, RAG, RLHF, reasoning, fine-tuning, scaling, and hallucination. Graph retrieval finds chunks connected to concepts in the query and combines them with semantic retrieval.

This is a lightweight concept graph, not a full automatically extracted knowledge graph. It does not yet infer arbitrary author, paper, model, dataset, or paper-to-paper relationships.

### Web Search

Explicit prompts containing terms such as `search`, `latest`, `news`, `internet`, or `browse` use DuckDuckGo retrieval. Results are added as title, URL, and snippet context.

Example:

```text
Search the web about Harness Engineering.
```

Web search is separate from local retrieval and depends on network access and successful result parsing.

## Agentic RAG

Complex prompts are handled by `backend/AgenticRAG.py`. The current controller is deterministic and bounded rather than an LLM-based planner.

For a query such as:

```text
Compare how LoRA, RLHF, and DeepSeek-R1 improved LLMs.
Use research papers and verify any missing information from the web.
```

the controller:

1. Retrieves graph-linked local context.
2. Detects named topics.
3. Searches each topic independently.
4. Retrieves `Books.txt` if books are requested.
5. Checks whether requested topics are missing.
6. Searches the web when verification is requested or local context is empty.
7. Combines the evidence and stops after a bounded number of steps.

Topic-specific retrieval prevents one high-scoring document from dominating a multi-topic answer. Each tool call records its name, duration, returned sources, and whether it produced context.

## Evaluation

Evaluation code is separate from production retrieval:

- `evaluation/evaluation.py` contains the metric functions.
- `evaluation/questions.json` contains labeled questions.
- `evaluation/run_evaluation.py` runs the cases.
- `evaluation/latest_report.json` stores the latest report.

The evaluation cases identify the intended `retrieval_type`, expected sources, concepts, topics, tools, and claims.

The implemented metrics are:

- Retrieval precision, recall, F1, hit rate, and source coverage.
- Concept recall and graph-path accuracy.
- Tool-selection accuracy, step efficiency, and planning success.
- Answer relevance, completeness, faithfulness, citation correctness, and citation coverage.
- Planning, retrieval, web-search, TTFT, and full-response latency metrics.

Agentic RAG exposes the following telemetry through the chat response:

- `agent_trace`
- `agent_tool_calls`
- `agent_latencies_ms`
- retrieved sources
- missing topics
- useful steps
- TTFT
- full response time

Run the evaluator from the project root:

```powershell
python evaluation/run_evaluation.py
```

The report is written to:

```text
evaluation/latest_report.json
```

The evaluator now generates one isolated LLM answer for each question using the retrieved context, then evaluates that answer. The flow is:

```text
Question
  -> Agentic RAG retrieval
  -> isolated LLM answer generation
  -> answer and citation evaluation
  -> latest_report.json
```

Answer metrics check whether expected topics are addressed, expected claims are supported by the retrieved context, and expected sources are cited. Matching normalizes punctuation and hyphenation, so `fine-tuning` and `fine tuning` are treated equivalently.

Answer-quality metrics may still be `0.0` if answer generation fails or no answer is supplied. The current checks are deterministic text-based checks; a separate LLM judge for deeper semantic faithfulness and answer quality is not implemented yet.

## Project Structure

```text
KnowledgeKit/
├── backend/
│   ├── AgenticRAG.py       # bounded multi-step retrieval controller
│   ├── Chunking.py         # PDF extraction and text chunking
│   ├── Chromadb.py         # ChromaDB storage
│   ├── Embedding.py        # embedding generation
│   ├── GraphRAG.py         # concept graph construction and retrieval
│   ├── Retrieval.py        # keyword, semantic, and web retrieval
│   ├── indexing.py         # document indexing and graph rebuild
│   ├── messages.py         # query routing and LLM orchestration
│   └── server.py            # local HTTP server
├── Documents/              # local PDF and TXT sources
├── evaluation/
│   ├── evaluation.py       # evaluation metrics
│   ├── questions.json      # labeled evaluation cases
│   ├── run_evaluation.py   # evaluation runner
│   └── latest_report.json  # latest generated report
├── frontend/               # browser client
├── chroma_db/              # local ChromaDB data
├── graph_store.json        # local concept graph
├── requirements.txt
└── .env                    # local configuration, ignored by Git
```

## Requirements

- Python 3.10 or newer.
- Dependencies listed in `requirements.txt`.
- An embedding service configured by the project.
- An OpenAI-compatible chat endpoint configured in `.env`.
- Network access for web-search queries.

Install dependencies:

```powershell
pip install -r requirements.txt
```

## Configuration

Create `.env` in the project root:

```env
Global_API_MODEL=your-model-name
Global_API_URL=https://your-openai-compatible-endpoint/v1
Global_API_KEY=your-api-key
```

`.env` is ignored by Git and must not be committed.

## Running The Application

### 1. Add documents

Place `.pdf` and `.txt` files in `Documents/`. The current collection includes LLM guides, research papers, and `Books.txt`.

### 2. Build the indexes

Run from the project root:

```powershell
python backend/indexing.py
```

This extracts PDF text when needed, creates embeddings, stores chunks in ChromaDB, and rebuilds `graph_store.json`.

### 3. Start the server

```powershell
python backend/server.py
```

Open:

```text
http://127.0.0.1:8000
```

### 4. Run evaluation

```powershell
python evaluation/run_evaluation.py
```

## Example Questions

```text
What is LoRA?
```

```text
Give me books about LLMs.
```

```text
Tell me how LLMs improved from research articles.
```

```text
Compare how LoRA, RLHF, and DeepSeek-R1 improved LLMs.
Use research papers and verify any missing information from the web.
```

```text
Search the web about Harness Engineering.
```

## Operational Notes

- Re-index after adding documents or changing chunking or graph concepts.
- The current Chroma storage creates new UUIDs when indexing, so repeated indexing can create duplicate chunks.
- The graph is rebuilt from the current indexing input, but existing Chroma records are not automatically replaced.
- Graph retrieval is local and lightweight; embeddings, web requests, and LLM generation usually dominate latency.
- Web retrieval can return no context if the network request or HTML parsing fails.
- The current concept graph is not a full GraphRAG knowledge graph.
- Answer-quality evaluation requires a generated answer to be passed into the evaluation layer.

## Documentation

- [NaiveRAG.md](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/NaiveRAG.md)
- [Adv+HybridRAG.md](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/Adv+HybridRAG.md)
- [GraphRAG+Websearch.md](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/GraphRAG%2BWebsearch.md)
- [AgenticRAG+Evaluation.md](/C:/Users/sai%20jahnavi/Desktop/Project/KnowledgeKit/AgenticRAG%2BEvaluation.md)

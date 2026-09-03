# Agentic RAG and Evaluation

## 1. Purpose

The original KnowledgeKit pipeline used fixed routing:

```text
User query -> selected retriever -> context -> LLM answer
```

That approach works for direct questions, but complex questions need several retrieval actions. For example:

```text
Compare how LoRA, RLHF, and DeepSeek-R1 improved LLMs.
Use research papers and verify any missing information from the web.
```

This question requires separate evidence for three topics, graph retrieval, research-paper retrieval, missing-information analysis, and web verification. Agentic RAG adds a bounded controller that plans and evaluates these actions.

## 2. Current Agentic RAG Architecture

```text
User query
    |
    v
AgenticRAG.py
    |
    +--> GraphRAG concept retrieval
    +--> Targeted local retrieval for each named topic
    +--> Books.txt retrieval when books are requested
    +--> Missing-topic evaluation
    +--> Web verification when requested or local evidence is empty
    |
    v
Combined, source-labelled context
    |
    v
messages.py
    |
    v
LLM answer with TTFT and full-response timing
```

The implementation is intentionally deterministic. The controller uses rules and bounded steps instead of asking another LLM to decide which tool to call. This makes the first version easier to debug, measure, and reproduce.

## 3. Implementation Files

| File | Responsibility |
| --- | --- |
| `backend/AgenticRAG.py` | Plans retrieval actions, executes tools, evaluates coverage, and records traces. |
| `backend/GraphRAG.py` | Retrieves chunks connected to recognized concepts in `graph_store.json`. |
| `backend/Retrieval.py` | Provides keyword, semantic, and DuckDuckGo web retrieval. |
| `backend/messages.py` | Detects complex queries and sends the final context to the LLM. |
| `backend/indexing.py` | Builds ChromaDB and regenerates the concept graph. |
| `backend/evaluation.py` | Calculates evaluation metrics from labeled cases and run results. |
| `evaluation/questions.json` | Stores questions, expected sources, concepts, tools, and claims. |
| `evaluation/run_evaluation.py` | Runs the evaluation cases and writes the report. |
| `evaluation/latest_report.json` | Stores the latest evaluation output. |

## 4. Agentic Retrieval Flow

### Step 1: Detect query complexity

`messages.py` detects complex prompts containing signals such as:

- `compare`
- `verify`
- `missing information`
- `use research papers`
- `multiple sources`

The example comparison query matches this route and is sent to `run_agentic_retrieval()`.

### Step 2: Retrieve local evidence

The agent first searches local knowledge:

1. Graph retrieval finds chunks connected to concepts such as LLM, LoRA, RLHF, reasoning, and reinforcement learning.
2. Topic decomposition identifies named topics in the query.
3. Each topic is searched independently instead of relying on one global semantic result.

The topic-specific calls are:

```text
search_context("LoRA")
search_context("RLHF")
search_context("DeepSeek-R1")
```

This prevents one high-scoring document, such as the DeepSeek-R1 paper, from hiding evidence about LoRA or RLHF.

### Step 3: Record tool results

Every tool call records:

- tool name
- duration in milliseconds
- returned sources
- whether context was returned

The trace is printed to the server log and returned in the chat response.

### Step 4: Evaluate coverage

The agent checks whether requested topics appear in the gathered context. It records:

```text
missing topics
verification requested
```

This is the decision point that distinguishes the flow from static routing.

### Step 5: Verify with the web

When the user asks to verify information, or when local context is empty, the agent calls `search_web_context()`.

The web results contain:

- result title
- URL
- search snippet

The web context is appended to the local evidence and labeled separately.

### Step 6: Combine and stop

The first version has a maximum of three workflow steps:

```text
Step 1: local graph and targeted retrieval
Step 2: web verification when needed
Step 3: combine evidence and stop
```

The bounded limit prevents infinite searches, repeated tool calls, and uncontrolled latency.

## 5. Evidence From the Scenarios

### Scenario 1: Before Agentic RAG

The initial response used only the available DeepSeek-R1 context and could not compare LoRA or RLHF. It also stated that web verification was unavailable.

![Initial incomplete comparison response](image-22.png)

This showed two problems:

- A global retrieval result was dominated by one research paper.
- The system did not evaluate which requested topics were missing before answering.

### Scenario 2: Agentic response

After targeted retrieval and context combination, the response produced a comparison table for LoRA, RLHF, and DeepSeek-R1.

![Agentic comparison response](image-23.png)

The detailed response explains each method separately.

![Detailed comparison of the three methods](image-24.png)

### Scenario 3: Agent trace

The log demonstrates the agent’s sequence:

```text
Agent step 1: retrieve local evidence.
Graph retrieval returned concept-linked chunks.
Targeted retrieval returned evidence for LoRA.
Targeted retrieval returned evidence for RLHF.
Targeted retrieval returned evidence for DeepSeek-R1.
Agent evaluation: missing topics=none, verification requested=True.
Agent step 2: ... search the web.
Web retrieval returned external verification context.
Agent step 3: combine evidence and stop.
```

![Agent execution trace](image-25.png)

### Scenario 4: Retrieved local context

Graph retrieval returned a concept-linked book chunk.

![Graph context from Books.txt](image-25.png)

The DeepSeek-R1 paper supplied research context about reinforcement learning, reasoning, and model improvement.

![Graph context from the DeepSeek-R1 paper](image-26.png)

The LLM guide supplied supporting information about fine-tuning and LoRA.

![Supporting context from the LLM guide](image-27.png)

### Scenario 5: Web verification

The web-search tool returned external results related to DeepSeek-R1 and reasoning.

![Web verification context](image-28.png)

The final response combined local research evidence and web context.

![Final comparison response](image-29.png)

![Continuation of the final comparison response](image-30.png)

## 6. Why Agentic RAG Helps Here

Agentic RAG is useful for this project because the question is not a single lookup. It contains multiple entities and actions:

```text
LoRA       -> retrieve and explain
RLHF       -> retrieve and explain
DeepSeek-R1 -> retrieve and explain
Comparison -> organize differences
Verification -> search the web when required
```

The benefits are:

- Better coverage of multi-topic questions.
- Less chance that one document dominates retrieval.
- Explicit missing-topic detection.
- Conditional web verification.
- Source-labelled evidence for the final answer.
- Tool and latency traces for debugging.
- Bounded execution to control cost and response time.

The graph lookup itself is lightweight because it reads a local JSON graph. Overall latency can still be dominated by embeddings, web requests, and LLM generation.

## 7. Evaluation Design

Evaluation is separate from production retrieval. The evaluator uses labeled cases that define what should have been retrieved.

The sample cases are stored in `evaluation/questions.json`.

![Evaluation test cases](image-31.png)

Each case can define:

- `retrieval_type`
- expected sources
- expected concepts
- expected topics
- expected tools
- expected claims

Example:

```json
{
  "id": "llm_research_comparison",
  "retrieval_type": "agentic_multi_source",
  "expected_sources": [
    "LORA_LAN.pdf",
    "DeepSeek-R1_incentivizes_reasoning_LLMs.pdf"
  ],
  "expected_concepts": ["lora", "rlhf", "deepseek-r1", "llm"],
  "expected_tools": [
    "search_graph_context",
    "search_context",
    "search_web_context"
  ]
}
```

## 8. Evaluation Metrics

All metrics are implemented in `evaluation/evaluation.py` and are grouped by evaluation target:

```text
Retrieval: Precision, Recall, F1, Hit Rate, Source Coverage
Graph: Concept Recall, Graph-path Accuracy
Agent: Tool-selection Accuracy, Step Efficiency, Planning Success
Answer: Relevance, Completeness, Faithfulness, Citation Correctness, Citation Coverage
Performance: Latency Metrics
```

### Retrieval metrics

- Precision: proportion of retrieved sources that are expected.
- Recall: proportion of expected sources that were retrieved.
- F1: balance between precision and recall.
- Hit rate: whether at least one expected source was retrieved.
- Source coverage: percentage of expected sources found.

These metrics compare the sources returned by the agent with the `expected_sources` in each labeled case.

### Graph metrics

- Concept recall: expected concepts found in the returned context.
- Graph-path accuracy: expected graph relationships that match actual graph edges.

The current graph contains `part_of` and `mentions` edges. It does not yet contain automatic paper-to-paper or author-to-paper relationships, so relationship evaluation is limited to the graph structure that currently exists.

### Agent metrics

- Tool-selection accuracy: expected retrieval tools selected.
- Step efficiency: useful workflow phases divided by total phases.
- Planning success: expected tools or tasks completed.
- Tool call count and returned sources.

### Answer metrics

- Answer relevance: requested topics present in the answer.
- Completeness: requested topics addressed.
- Faithfulness: expected claims supported by retrieved context.
- Citation correctness: claims linked to the correct source.
- Citation coverage: factual claims with supporting citations.

These metrics require an answer. The evaluation runner now generates an isolated LLM answer from each question and its retrieved context, then passes that answer into the evaluation functions. If an answer is unavailable, the metrics may still appear as `0.0`; this means “not evaluated,” not necessarily “bad answer.”

### Automatic answer evaluation

`evaluation/run_evaluation.py` uses the configured OpenAI-compatible endpoint to generate one answer per test case. It does not reuse the production conversation history, so one evaluation question cannot influence another.

The flow is:

```text
Evaluation question
    |
    v
Agentic RAG retrieves context
    |
    v
LLM generates an isolated answer
    |
    v
evaluation.py checks the answer against context and expected claims
    |
    v
latest_report.json
```

Answer evaluation checks:

- Relevance: whether expected topics appear in the answer.
- Completeness: whether all requested topics are addressed.
- Faithfulness: whether expected claims appear in both the answer and retrieved context.
- Citation correctness: whether the answer cites the expected source for a claim.
- Citation coverage: whether expected claims have source citations.

Matching normalizes punctuation and hyphenation, so `fine-tuning` and `fine tuning` are treated equivalently.

### Performance metrics

The system records:

- planning time
- graph retrieval time
- semantic retrieval time
- keyword retrieval time
- web-search time
- total retrieval time
- time to first token
- full response time

## 9. Agent Trace and Evaluation Inputs

`AgenticRAG.py` records the execution data required by the evaluation layer:

- Tools called.
- Retrieved sources.
- Retrieval durations.
- Missing topics.
- Useful steps.
- Agent trace messages.
- TTFT.
- Full response time.

The chat response exposes these values through `agent_trace`, `agent_tool_calls`, and `agent_latencies_ms`.

The labeled cases are stored in [`evaluation/questions.json`](<C:\Users\sai jahnavi\Desktop\Project\KnowledgeKit\evaluation\questions.json>). Each case defines expected sources, concepts, tools, topics, and claims.

The evaluation runner is [`evaluation/run_evaluation.py`](<C:\Users\sai jahnavi\Desktop\Project\KnowledgeKit\evaluation\run_evaluation.py>). It runs Agentic RAG against the cases and generates `evaluation/latest_report.json`.

## 10. Evaluation Execution

Run the evaluator from the project root:

```powershell
python evaluation/run_evaluation.py
```

The runner:

1. Loads `evaluation/questions.json`.
2. Runs Agentic RAG for each question.
3. Records tool calls, sources, missing topics, and retrieval timings.
4. Generates an isolated answer using the configured LLM.
5. Records answer TTFT and full generation time.
6. Calculates retrieval, concept, agent, answer, and latency metrics.
7. Writes `evaluation/latest_report.json`.

The latest report shows the result for the comparison case.

![Evaluation report](image-32.png) ![alt text](image-33.png)

## 11. Interpreting the Current Report

For the comparison case:

```text
concept_recall: 1.0
tool_selection_accuracy: 1.0
hit_rate: 1.0
source_coverage: 0.5
answer metrics: generated from the current LLM response
```

Interpretation:

- All expected concepts were found.
- The expected retrieval tools were selected.
- At least one expected source was found.
- Only half of the expected local sources were identified in the report’s source set.
- Answer metrics are calculated only when answer generation succeeds.

Precision can be low when web sources or additional documents are retrieved but are not listed in `expected_sources`. The evaluation dataset must include every source that is considered valid for that test case.

## 12. Current Limitations

The current implementation is a deterministic Agentic RAG prototype. It does not yet:

- use an LLM as a dynamic planner
- automatically extract arbitrary entities and relationships
- use a second LLM judge for subjective answer quality
- deduplicate every repeated chunk across all tool outputs
- guarantee that web search returns results in every environment

The system should therefore be described as:

> Bounded, rule-based Agentic RAG with concept-graph retrieval, targeted local retrieval, web verification, and evaluation instrumentation.

## 13. Recommended Next Evaluation Improvement

The next improvement is a separate LLM judge for semantic faithfulness, answer quality, and citation correctness. The current deterministic checks are useful and reproducible, but they rely on normalized text and expected claims rather than deep semantic judgment.

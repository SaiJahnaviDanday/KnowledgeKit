from openai import AsyncOpenAI
import asyncio
import os 
import re
import time
from dotenv import load_dotenv
from Retrieval import search_context, search_web_context
from GraphRAG import search_graph_context
from AgenticRAG import run_agentic_retrieval

# Load .env file
load_dotenv()

model = os.getenv("Global_API_MODEL")
client = AsyncOpenAI(
    base_url=os.getenv("Global_API_URL"),   
    api_key=os.getenv("Global_API_KEY")
)   
messages = [
    {"role": "system",
     "content": "You are a helpful AI assistant. "
            "Use only the provided context when it is relevant to answer the user's question. for example, if the user asks a question about a specific document, you should only use information from that document to answer the question. "
            "If the answer cannot be found in the context and you don't know the answer, "
            "say 'I don't know'."}
]

DOCUMENT_HINTS = {
    "book",
    "books",
    "document",
    "pdf",
    "chapter",
    "summary",
    "author",
    "title",
    "year",
    "page",
    "pages",
    "book name",
    "llm"
}


def should_skip_retrieval(user_prompt: str) -> bool:
    normalized = user_prompt.strip().lower()
    greeting_starters = (
        "hi",
        "hello",
        "hey",
        "good morning",
        "good afternoon",
        "good evening",
    )

    return normalized in greeting_starters or any(
        normalized.startswith(f"{greeting} ") for greeting in greeting_starters
    )


def is_specific_document_query(user_prompt: str) -> bool:
    normalized = user_prompt.strip().lower()
    tokens = [token for token in normalized.split() if token]

    if len(tokens) >= 4:
        return True

    if any(hint in normalized for hint in DOCUMENT_HINTS):
        return True

    if any(char.isdigit() for char in normalized):
        return True

    if "\"" in normalized or "'" in normalized:
        return True

    return False


def is_book_query(user_prompt: str) -> bool:
    normalized = user_prompt.strip().lower()
    return bool(re.search(r"\bbooks?\b", normalized))


def is_mixed_book_query(user_prompt: str) -> bool:
    normalized = user_prompt.strip().lower()
    explanation_signals = (
        "tell me",
        "explain",
        "what is",
        "what are",
        "how does",
        "about",
    )
    recommendation_signals = ("suggest", "recommend", "give me", "find")
    return (
        is_book_query(normalized)
        and any(signal in normalized for signal in explanation_signals)
        and any(signal in normalized for signal in recommendation_signals)
    )


def should_use_web_search(user_prompt: str) -> bool:
    normalized = user_prompt.strip().lower()
    web_signals = (
        "search",
        "search about",
        "latest",
        "current",
        "today",
        "news",
        "web",
        "internet",
        "search the web",
        "look up",
        "online",
        "browse",
    )
    return any(signal in normalized for signal in web_signals)


def should_use_graph_search(user_prompt: str) -> bool:
    normalized = user_prompt.strip().lower()
    graph_topics = ("research", "article", "paper", "llm", "model", "technique")
    graph_relationships = (
        "how did",
        "how has",
        "influenced",
        "relationship",
        "connected",
        "evolved",
        "improved",
        "introduced",
        "led to",
    )
    return (
        any(topic in normalized for topic in graph_topics)
        and any(signal in normalized for signal in graph_relationships)
    )


def should_use_agentic_rag(user_prompt: str) -> bool:
    normalized = user_prompt.strip().lower()
    complex_signals = (
        "compare",
        "verify",
        "missing information",
        "use research papers",
        "multiple sources",
        "step by step",
    )
    return sum(signal in normalized for signal in complex_signals) >= 2


async def chat(user_prompt: str, stream: bool = True):
    messages.append({"role": "user", "content": user_prompt})
    print(f"User prompt: {user_prompt}")
    request_messages = list(messages)
    request_started_at = time.perf_counter()
    agent_result = None

    if should_skip_retrieval(user_prompt):
        print("Skipping retrieval for greeting-like prompt.")
    else:
        context = ""
        if should_use_agentic_rag(user_prompt):
            agent_result = run_agentic_retrieval(user_prompt, max_steps=3)
            context = agent_result["context"]
            for trace_entry in agent_result["trace"]:
                print(trace_entry)
            print(f"Agentic retrieval context:\n{context}\n")
        elif should_use_web_search(user_prompt):
            context = search_web_context(user_prompt, max_results=3)
            print(f"Web context:\n{context}\n")
            if not context:
                print("Web search returned no context.")
        elif should_use_graph_search(user_prompt):
            graph_context = search_graph_context(user_prompt, max_chunks=5)
            semantic_context = search_context(
                user_prompt,
                n_results=8,
                max_distance=1.2,
                max_chunks=3,
                keyword_first=False,
            )
            context = "\n\n---\n\n".join(
                part for part in (graph_context, semantic_context) if part
            )
            print(f"Graph and semantic context:\n{context}\n")
        elif is_specific_document_query(user_prompt):
            mixed_book_query = is_mixed_book_query(user_prompt)
            if mixed_book_query:
                explanation_context = search_context(
                    user_prompt,
                    n_results=8,
                    max_distance=1.2,
                    max_chunks=3,
                    keyword_first=False,
                )
                books_context = search_context(
                    f"books related to {user_prompt}",
                    n_results=8,
                    max_distance=1.2,
                    max_chunks=3,
                    source_filter="Books.txt",
                    keyword_first=False,
                )
                context = "\n\n---\n\n".join(
                    part for part in (explanation_context, books_context) if part
                )
            else:
                source_filter = "Books.txt" if is_book_query(user_prompt) else None
                context = search_context(
                    user_prompt,
                    n_results=5,
                    max_distance=1.2,
                    max_chunks=3,
                    source_filter=source_filter,
                )
            print(f"Retrieved context:\n{context}\n")
        else:
            print("Skipping retrieval for vague prompt without document-specific intent.")

        if context:
            context_message = {
                "role": "system",
                "content": f"""
        Relevant information from the available context source after filtering and deduplication:

    {context}
    """
            }
            request_messages.append(context_message)

    # Build messages for THIS request
    print(f"Sending request to model '{model}' with {len(request_messages)} messages...")
    response = await client.chat.completions.create(
        model=model,
        messages=request_messages,
        stream=True
    )

    full_response = ""
    first_token_at = None

    async for chunk in response:
        content = chunk.choices[0].delta.content
        if content:
            if first_token_at is None:
                first_token_at = time.perf_counter()
                ttft_ms = (first_token_at - request_started_at) * 1000
                print(f"\nTime to first token: {ttft_ms:.2f} ms")
            print(content, end="", flush=True)
            full_response += content

    total_ms = (time.perf_counter() - request_started_at) * 1000
    ttft_ms = ((first_token_at - request_started_at) * 1000) if first_token_at else None

    messages.append({"role": "assistant", "content": full_response})
    print()
    print(f"Full response time: {total_ms:.2f} ms")

    return {
        "reply": full_response,
        "ttft_ms": ttft_ms,
        "total_ms": total_ms,
        "agent_trace": agent_result["trace"] if agent_result else [],
        "agent_tool_calls": agent_result["tool_calls"] if agent_result else [],
        "agent_latencies_ms": agent_result["latencies_ms"] if agent_result else {},
    }
    
async def main():
    print("Chat with AI (type 'quit' to exit)\n")
    while True:
        user_input = input("You: ")
        if user_input.lower() in ["quit", "exit", "q"]:
            print("Goodbye!")
            break
        await chat(user_input)
        
if __name__ == "__main__":
    asyncio.run(main())

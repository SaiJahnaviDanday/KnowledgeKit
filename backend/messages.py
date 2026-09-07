from openai import AsyncOpenAI
import asyncio
import os 
import time
from dotenv import load_dotenv
from AgenticRAG import run_autonomous_retrieval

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


def should_use_agentic_rag(user_prompt: str) -> bool:
    """Use the autonomous planner for every non-greeting user request."""
    return bool(user_prompt.strip())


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
            agent_result = await run_autonomous_retrieval(user_prompt, max_steps=4)
            context = agent_result["context"]
            for trace_entry in agent_result["trace"]:
                print(trace_entry)
            print(f"Autonomous agent context:\n{context}\n")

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
        "agent_planner_type": agent_result["planner_type"] if agent_result else None,
        "agent_stop_reason": agent_result["stop_reason"] if agent_result else None,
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

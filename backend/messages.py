from openai import AsyncOpenAI
import asyncio
import os 
from dotenv import load_dotenv
from Retrieval import search_context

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


async def chat(user_prompt: str, stream: bool = True):
    messages.append({"role": "user", "content": user_prompt})
    print(f"User prompt: {user_prompt}")
    request_messages = list(messages)

    if should_skip_retrieval(user_prompt):
        print("Skipping retrieval for greeting-like prompt.")
    else:
        context = search_context(user_prompt, 5)
        print(f"Retrieved context:\n{context}\n")
        context_message = {
            "role": "system",
            "content": f"""
        Relevant information from the knowledge base:

    {context}
    """
        }
        request_messages.append(context_message)

    # Build messages for THIS request
    print(f"Sending request to model '{model}' with {len(request_messages)} messages...")
    response = await client.chat.completions.create(
        model=model,
        messages=request_messages,
        stream=stream
    )
    if stream:
        full_response = ""
        async for chunk in response:
           # print(chunk)
            content = chunk.choices[0].delta.content
            if content:
                print(content, end="", flush=True)
                full_response += content
        messages.append({"role": "assistant", "content": full_response})
        print()  # New line after response
        return full_response
    else:
        assistant_msg = response.choices[0].message.content
        messages.append({"role": "assistant", "content": assistant_msg})
        return assistant_msg
    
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

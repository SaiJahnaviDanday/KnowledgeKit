from ollama import Client

client = Client(host="http://localhost:11434")

response = client.chat(
    model="kimi-k2.7-code:cloud",
    messages=[
        {
            "role": "user",
            "content": "Hi, which model are you using?"
        }
    ]
)

print(response)


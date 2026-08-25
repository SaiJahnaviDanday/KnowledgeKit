from ollama import Client

client = Client(host="http://localhost:11434")

def create_embedding(text):
    response = client.embed(
        model="nomic-embed-text",
        input=text
    )

    return response["embeddings"][0]
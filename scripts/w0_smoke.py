import os
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def check_deepseek() -> None:
    from openai import OpenAI

    # Initiat LLM
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    base_url="https://api.deepseek.com"
    if not api_key:
        raise ValueError("Environment variable 'DEEPSEEK_API_KEY' is not set")
    
    client = OpenAI(api_key=api_key, base_url=base_url)

    question = "用一句话解释什么是 RAG"
    resp = client.chat.completions.create(
        model="deepseek-flash",
        messages=[{"role": "user", "content": question}],
    )

    # Print the response
    print(resp.choices[0].message.content)
    print(resp.usage) # show token usage


def check_embedding() -> None:
    from sentence_transformers import SentenceTransformer

    # Load the bge-m3 model
    model = SentenceTransformer(str(ROOT / "bge-m3"))

    # Encode two sentences and normalize the embeddings
    vecs = model.encode([
        "RAG 通过检索外部知识来减少大模型幻觉",
        "Retrieval-Augmented Generation reduces hallucination by retrieving external knowledge"
    ], normalize_embeddings=True)

    # calculate and print the cosine similarity between the two vectors
    print(vecs[0] @ vecs[1])


if __name__ == "__main__":
    #print("=== DeepSeek ===")
    #check_deepseek()
    print("=== bge-m3 ===")
    check_embedding()
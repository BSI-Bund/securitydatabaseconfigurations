"""Use the optional Ollama service via Weaviate REST and GraphQL over HTTPS."""
import os

from weaviate_https import api, ensure_collection


def main():
    endpoint = os.getenv("OLLAMA_ENDPOINT_WEAVIATE", "http://ollama:11434")
    modules = {
        "text2vec-ollama": os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text"),
        "generative-ollama": os.getenv("OLLAMA_GENERATE_MODEL", "llama3.2"),
    }
    active = api("GET", "meta").get("modules") or {}
    if not modules.keys() <= active.keys():
        raise SystemExit("Enable text2vec-ollama and generative-ollama and load both models first.")
    ensure_collection({
        "class": "QuestionOllama",
        "vectorizer": "text2vec-ollama",
        "moduleConfig": {name: {"apiEndpoint": endpoint, "model": model}
                         for name, model in modules.items()},
        "properties": [{"name": field, "dataType": ["text"]}
                       for field in ("question", "category")],
    })
    api("POST", "objects", {
        "class": "QuestionOllama",
        "properties": {"question": "What is a vector database?", "category": "databases"},
    }, timeout=120)
    result = api("POST", "graphql", {"query": """
        { Get { QuestionOllama(nearText: {concepts: ["vector databases"]}, limit: 1) {
          question
          _additional { generate(singleResult: {prompt: "Answer in two sentences: {question}"}) {
            singleResult error
          } }
        } } }
    """}, timeout=180)
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    for item in result["data"]["Get"]["QuestionOllama"]:
        answer = item["_additional"]["generate"]
        if answer.get("error"):
            raise RuntimeError(answer["error"])
        print(item["question"], answer["singleResult"])


if __name__ == "__main__":
    main()

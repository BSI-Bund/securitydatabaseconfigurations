"""Create sample data and read it back through verified HTTPS."""
from weaviate_https import api, ensure_collection


def main():
    ensure_collection({
        "class": "Question",
        "vectorizer": "none",
        "properties": [{"name": field, "dataType": ["text"]}
                       for field in ("answer", "question", "category")],
    })
    item = api("POST", "objects", {
        "class": "Question",
        "properties": {"question": "What is TLS?", "answer": "Transport Layer Security",
                       "category": "Networking"},
        "vector": [1, 0, 0, 0],
    })
    print(api("GET", "objects/Question/" + item["id"])["properties"])


if __name__ == "__main__":
    main()

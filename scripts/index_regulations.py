"""Build an opt-in learned vector index. Requires PostgreSQL and embedding extras."""
import json
from pathlib import Path
from app.vector_search import embed, replace_index, MODEL_ID

def main():
    path = Path(__file__).resolve().parents[1] / "data/regulations.json"
    sources = json.loads(path.read_text(encoding="utf-8"))
    vectors = embed([s["title"] + "\n" + s["topic"] + "\n" + s["text"] for s in sources])
    digest = replace_index(sources,vectors)
    print(f"Indexed {len(sources)} sources with {MODEL_ID}; corpus {digest}")

if __name__ == "__main__":
    main()

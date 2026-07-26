# Patch Oracle

A retrieval-augmented question answering system over VALORANT patch notes. Ask a
natural-language question and get an answer drawn only from the actual patch notes,
with every change cited to its patch version — or an explicit "I don't know" when the
notes don't cover it.

## Why

Large language models answer confidently even when they are wrong. Patch Oracle is a
small, honest RAG pipeline built to explore the opposite: a system that only answers
from retrieved source text, cites where each claim came from, and refuses when it has
no grounding. The domain (game patch notes) is deliberately keyword-resistant —
"when did they nerf Yoru's dash?" shares almost no words with the note that answers it,
so plain keyword search fails and semantic retrieval is genuinely needed.

## How it works

1. **Chunking** (`loader.py`) — patch notes are split into one chunk per change, and
   each chunk is tagged with the patch version it came from (parsed from the filename).
2. **Embedding & storage** (`embed.py`) — chunks are embedded and stored in a
   persistent ChromaDB collection, with the patch version kept as metadata. Stable,
   patch-scoped IDs plus upsert allow re-running without duplicating data.
3. **Retrieval** (`search.py`) — a question is embedded and the nearest chunks are
   returned by cosine distance (top-K).
4. **Grounded generation** (`answer.py`) — the retrieved chunks, the question, and a
   grounding instruction are sent to the Claude API. The model must answer only from
   the chunks, cite the patch number for every change, prefer newer patches on
   conflict, and return "I don't know" otherwise.
5. **Logging** — every request (question, retrieved chunks, distances, and answer) is
   appended to a JSONL log for replay and auditing.

## Design notes

- **Lineage** is real: each chunk stores its patch version as metadata, and answers
  cite it. **Conflict resolution** is prompt-instructed rather than deterministic code —
  the retrieved chunks carry their versions and the model is told to prefer the newest.
- The **validation gate** is a grounding instruction, not a separate classifier. It is
  simple but effective: asked about an agent absent from the notes, the system refuses
  rather than inventing a change.
- The embedding model (`all-MiniLM-L6-v2`) is bundled with ChromaDB and runs locally.
  ChromaDB itself is not a model — it stores vectors and computes distances. The
  learned component is the embedding model; the retrieval is mechanical.

## Stack

- Python
- ChromaDB (vector store + bundled embedding model)
- Claude API (grounded answer generation)

## Running it

```bash
# install
pip install chromadb anthropic python-dotenv

# set your key in a .env file (never commit this)
# ANTHROPIC_API_KEY=your_key_here

# build the vector store once (re-run when patch notes change)
python embed.py

# ask a question (edit the question in main(), or wire up your own input)
python answer.py
```

Patch notes live as `.txt` files in `Planning/`, one file per patch, named like
`patch1301.txt`. The digits after `patch` become the version tag.

## Limitations

- Retrieval is capped at top-K, so answers spanning many changes across patches can be
  incomplete if K is too small.
- Conflict handling relies on the model following the grounding instructions rather than
  deterministic resolution in code.
- Ingestion is currently from cleaned static text files; a fetch-and-parse stage would
  be the natural next step.
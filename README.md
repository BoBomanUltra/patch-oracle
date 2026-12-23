# Patch Oracle

Ask a question about VALORANT patch notes and get an answer that cites the patch it came from.
If the notes don't cover it, the app says "I don't know" instead of guessing.

Patch notes are hard for keyword search: "when did they nerf Yoru's dash?" shares almost no words
with the note that answers it. So the app searches by meaning, then asks Claude to answer using only
what it found. This is called retrieval-augmented generation (RAG).

## How it works

```
Riot's site -> fetch.py -> parse.py -> schemas.py -> store.py -> ChromaDB
               download    split up    validate      upsert         |
                                                                    v
      web page <- api.py (cache, rate limit) <- answer.py <- search.py
                                                Claude        top 15 changes
```

| File | Job |
|---|---|
| `fetch.py` | Downloads every patch notes page. Retries server errors. Keeps a local copy. |
| `parse.py` | Splits a page into single changes, each with its agent and ability. |
| `schemas.py` | Pydantic rules. Bad records go to `data/rejected.jsonl`, not the database. |
| `store.py` | Saves changes under IDs made from their content, so a re-run never duplicates. |
| `search.py` | Finds the 15 best changes by meaning, shared words and date. Filters first if you name an agent, weapon, map or patch, or ask about buffs, nerfs or bug fixes. |
| `answer.py` | Asks Claude, checks that every cited patch was really retrieved, and logs the request. |
| `api.py` | FastAPI endpoints, a one-hour answer cache, and a rate limit. |
| `classifier.py` | Tags changes as buff, nerf, bug fix or other: DistilBERT against a simple baseline. |

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
echo "ANTHROPIC_API_KEY=your_key_here" > .env   # skip if you already have a .env
python -m patch_oracle.pipeline
uvicorn patch_oracle.api:app
```

Then open http://localhost:8000. The API docs are at `/docs`.

| Endpoint | What it does |
|---|---|
| `POST /ask` | Answers a question, with sources |
| `GET /search?q=...` | Shows the matching changes, without using Claude |
| `GET /patches/13.01` | Lists every change in one patch |
| `GET /health` | Says whether the app and database are working |

## Tests

```bash
pip install -r requirements-dev.txt -r requirements-ml.txt
playwright install chromium
pytest --cov --cov-fail-under=90
python -m eval.recall          # search quality on a fixed set of 4 patches
python -m eval.recall --full   # the same questions against the whole database
```

GitHub Actions runs all of these on every push, apart from `--full`. Claude is faked in tests, so they
are free and give the same result every time.

## Classifier

```bash
python -m patch_oracle.classifier label    # Claude labels every change that has no label yet
python -m patch_oracle.classifier train    # train both models on 90%, score them on the other 10%
python -m patch_oracle.classifier tag      # DistilBERT tags every change it was not trained on
```

The labels in `eval/labels.jsonl` were written by an LLM (Claude), not by hand.
Trained on 4,650 changes and tested on 517 that neither model saw:

| Model | Accuracy | Macro F1 |
|---|---|---|
| Baseline (TF-IDF + logistic regression) | 89.2% | 0.844 |
| DistilBERT | **93.0%** | **0.893** |

"Correct" here means matching Claude's label. Scores are saved to `eval/classifier_results.json`.

## Deploy

It runs on an AWS EC2 server (Ubuntu) in a Docker container. The server sets itself up from this user data:

```bash
#!/bin/bash
git clone https://github.com/BoBomanUltra/patch-oracle /opt/patch-oracle
/opt/patch-oracle/scripts/server_setup.sh
```

That builds the image and the database, then starts the app behind Caddy, which adds HTTPS. To add the Claude API key,
connect to the server and run `set-key`.

## Limits

- Only 15 changes are sent to Claude, so "list every change to X" can be incomplete.
- Only bullet points are read. Changes written as paragraphs or tables are missed.
- Trusting the newer patch when notes conflict is an instruction to Claude, not a rule in the code.
- The cache and rate limit live in memory, so they reset on restart and assume one server process.

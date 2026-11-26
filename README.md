# CV matching demo with Elasticsearch

A small, runnable demo of **filter → hybrid search → rerank** on 5,030 **synthetic** CVs.
No real people or data are involved.

You will compare four ways of matching a job description to CVs:

1. **Keyword (BM25)**: classic text search
2. **Semantic**: embeddings (Elasticsearch creates them for you through a `semantic_text` field)
3. **Hybrid**: BM25 + semantic, merged with Reciprocal Rank Fusion (RRF)
4. **Hybrid + rerank**: the hybrid top results re-scored by a cross-encoder reranker

Every job has 3 planted *good* CVs (worded differently from the job text) and 3 planted *decoys*
(stuffed with the job's keywords but in the wrong role, for example a recruiter or sales manager).
That lets you see where each technique helps or fails.

## What was and wasn't tested

- **Tested (offline, 17 passing tests):** data generation, index mapping, the JSON of all four queries,
  result handling, and the web UI with a stubbed backend.
- **Not tested:** anything against a real Elasticsearch. Elastic's servers are blocked in the sandbox
  where this was written, so **your first real run is the first real run**. If a step fails, see
  *Troubleshooting* at the bottom.
- With a local BM25 approximation, the keyword decoys reach the top 10 for all five jobs. Whether
  semantic search and the reranker push them out is exactly what you are testing. Don't assume it will.

---

## Step-by-step

### 1. Check Python is installed
1. Open a terminal. On Windows press the Windows key, type `PowerShell`, press Enter. On Mac press
   Cmd+Space, type `Terminal`, press Enter.
2. Type `python --version` (Mac/Linux: `python3 --version`) and press Enter.
3. You need **3.10 or newer** (for example `Python 3.12.4`). If you get "not found" or an older version,
   install the latest Python from https://www.python.org/downloads/ and reopen the terminal.

### 2. Unzip the project
1. Right-click `elastic-cv-demo.zip` and choose **Extract All…** (Windows) or double-click it (Mac).
2. Put the extracted folder somewhere easy, for example `Documents/elastic-cv-demo`.

### 3. Open a terminal inside the project folder
1. In the terminal, type `cd ` (with a trailing space), then drag the extracted folder onto the terminal
   window (or type the path), and press Enter. Example: `cd Documents/elastic-cv-demo`.
2. Type `ls` (Mac/Linux) or `dir` (Windows). You should see `app.py`, `config.py`, `README.md` and others.

### 4. Create and activate a virtual environment
Mac / Linux:
```
python3 -m venv .venv
source .venv/bin/activate
```
Windows PowerShell:
```
python -m venv .venv
.venv\Scripts\Activate.ps1
```
Your prompt should now start with `(.venv)`. If Windows says scripts are disabled, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and try the activate line again.
From here on, use `python` (not `python3`) in every command.

### 5. Install the packages
```
pip install -r requirements.txt
```
Wait until it finishes without red errors (about a minute).

### 6. Create your Elastic project and the `.env` file
Button names in Elastic's console change from time to time. If a label differs slightly, pick the closest one.

1. In a browser go to https://cloud.elastic.co/registration and sign up (email + password, or a
   Microsoft/Google account). Confirm the email if asked. Elastic offers a free trial; check the
   sign-up page for current terms.
   *Note:* you can also subscribe through the Azure Marketplace, but Azure free credits can't be used
   for Marketplace purchases, so the direct sign-up is simpler for a demo.
2. After signing in, click **Create project** (or the **Elasticsearch** tile).
3. Choose the project type **Elasticsearch**.
4. Name it `cv-demo`.
5. For **Cloud provider** choose **Azure**.
6. For **Region** choose the closest available one. I couldn't confirm that UK South is offered; North
   Europe (Ireland) and Germany West Central were on Microsoft's list.
7. Click **Create project** and wait (usually 1 to 2 minutes) until the project opens.
8. On the project's home page find the **Elasticsearch endpoint** (sometimes under *Connection details*).
   Click the copy icon. It looks like `https://cv-demo-xxxxxx.es.<region>.azure.elastic.cloud`.
   Paste it into a scratch note.
9. Click **Create API key** on the same page (or open the left menu **Management → API keys → Create
   API key**). Name it `cv-demo-key`, leave the defaults, click **Create**.
10. Copy the **Encoded** value. It is shown only once. Paste it into your scratch note.
11. Back in the terminal, create your settings file:
    - Mac/Linux: `cp .env.example .env`
    - Windows: `copy .env.example .env`
12. Open `.env` in a text editor (Windows: `notepad .env`; Mac: `open -e .env`).
13. After `ELASTIC_URL=` paste the endpoint (no spaces, no quotes). After `ELASTIC_API_KEY=` paste the
    Encoded API key. Leave the other lines as they are.
14. Save the file and close the editor.

### 7. Generate the synthetic data
```
python generate_data.py
```
Expected output: `Wrote 5030 CVs to data/cvs.jsonl and 5 jobs to data/jobs.json`.
(The data is deterministic, so you get the same CVs every time.)

### 8. See which models your project offers (and optionally pin them)
```
python list_endpoints.py
```
You get a table of `inference_id`, `task_type` and `service`.

- `text_embedding` or `sparse_embedding` rows are embedding models. If you do nothing, the index uses
  the project's default model for `semantic_text`.
- `rerank` rows are rerankers. If you do nothing, the demo picks the first rerank endpoint (preferring
  names containing "jina").
- If you want a specific one, open `.env` and put its `inference_id` after `EMBED_INFERENCE_ID=` or
  `RERANK_INFERENCE_ID=`, then save.
- **If there is no `rerank` row**, you can still run modes 1 to 3. See *Troubleshooting → Rerank endpoint not found*.

### 9. Create the index
```
python setup_index.py
```
Expected output: `Created index 'cv-demo' with mappings:` followed by the JSON. To start over later, run
`python setup_index.py --recreate`.

### 10. Load the data (small test first, then everything)
1. Quick test with 200 documents:
   ```
   python ingest.py --limit 200
   ```
   Expected: `Done. Indexed 200 documents into 'cv-demo'. Failures: 0`.
2. Load everything (this re-writes the same IDs, so nothing is duplicated):
   ```
   python ingest.py
   ```
   Expected: progress lines every 500 documents, then `Done. Indexed 5030 documents ... Failures: 0`.
   Elasticsearch creates the embeddings while indexing, so this can take a few minutes.

### 11. Check that it works
```
python check.py
```
You should see the document count (5030) and three results for each of bm25, semantic, hybrid and
(if available) hybrid_rerank.

### 12. Run the mini benchmark
```
python eval.py
```
For each of the five jobs and each mode it prints how many of the 3 good CVs and how many of the 3
decoys are in the top 10, plus the rank of the first good CV, and a total at the end. A good outcome
for the "hybrid + rerank" row is high *relevant* and low *decoys*.

### 13. Open the web UI
1. Run:
   ```
   streamlit run app.py
   ```
2. Your browser opens at http://localhost:8501. If it doesn't, type that address into the browser.
3. In the left sidebar, under **Choose a job**, pick `J1: Senior Data Engineer (Payments)`.
   The job text and filters fill in automatically.
4. Leave all four modes selected and click **Search**.
5. You get four columns, one per mode. Green ticks mark planted good CVs, warning signs mark decoys.
6. Click **Show the query sent to Elasticsearch** under any column to see the exact retriever JSON.
7. Try changing things and clicking **Search** again:
   - Untick a filter (for example remove `London`) to see how much the filter narrows the pool.
   - Edit the job description, for example replace "PySpark" with "Spark".
   - Move **Fusion window** and **Rerank window** and watch results and latency change.
8. Stop the app with Ctrl+C in the terminal.

### 14. Clean up (to stop charges)
1. Delete the index (optional): `python teardown.py --yes`
2. **Delete the project**: in the Elastic Cloud console open your projects list, open the menu for
   `cv-demo` (the three dots, or *Manage*), choose **Delete project**, and confirm.
   Serverless search compute does not scale to zero while idle, so deleting the project is what stops charges.

---

## How the files map to the ideas

| File | What it does |
|---|---|
| `generate_data.py` | Fake CVs + five jobs with planted good CVs and keyword decoys |
| `setup_index.py` | Index mapping: `cv_text` (BM25) copied into `cv_semantic` (`semantic_text`) |
| `ingest.py` | Bulk load; Elasticsearch generates embeddings at index time |
| `search_lib.py` | The four retriever builders: BM25, semantic, RRF hybrid, reranker wrapper |
| `eval.py` | Mini benchmark on the planted cases |
| `app.py` | Streamlit comparison UI |
| `tests/test_demo.py` | Offline tests (`pytest`) |

## Troubleshooting

- **`ModuleNotFoundError`**: the virtual environment isn't active. Repeat step 4, then step 5.
- **`ELASTIC_URL and ELASTIC_API_KEY are not set`**: the `.env` file is missing, or its values are blank,
  or it was saved with a different name (it must be exactly `.env`). Repeat step 6, items 11 to 14.
- **401 or 403 errors**: you pasted the wrong API key value. Create a new key and copy the **Encoded** one.
- **Connection errors**: the URL must start with `https://` and be the *Elasticsearch* endpoint (not Kibana),
  with nothing after the domain.
- **Error about `inference_id` when creating the index**: run `python list_endpoints.py`, choose an id whose
  task type is `text_embedding` or `sparse_embedding`, put it in `EMBED_INFERENCE_ID=`, then run
  `python setup_index.py --recreate` and `python ingest.py`.
- **Rerank endpoint not found** (or an error mentioning `text_similarity_reranker` or `inference`): run
  `python list_endpoints.py`. If a `rerank` row exists, put its id in `RERANK_INFERENCE_ID=`. If none exists, follow
  "create a rerank inference endpoint" in Elastic's semantic reranking documentation
  (https://www.elastic.co/guide/en/elasticsearch/reference/current/semantic-reranking.html), then repeat.
  Meanwhile, in the UI untick mode 4 in **Modes to compare**.
- **429 errors during ingest**: re-run with smaller batches, `python ingest.py --chunk-size 25`. It is safe to re-run.
- **Empty results**: your filters are too narrow, or the data isn't loaded. Run `python check.py`.
- **Tests**: `python -m pytest -q` should report 17 passed (needs no Elastic account).

## Ideas for next steps

- Swap the synthetic CVs for a small sample of your own, with consent and anonymisation.
- Point `EMBED_INFERENCE_ID` at an Azure OpenAI embedding endpoint (create it first through the Elasticsearch
  inference API) and compare quality against the built-in model.
- Run the same planted test (`eval.py` logic) against Azure AI Search to compare quality, latency and cost.
- Use a scoped, read-only API key for the UI and a separate write key for ingestion.

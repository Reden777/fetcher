# Artificial Analysis Intelligence fetcher

Fetches the live Artificial Analysis Intelligence Index for a model and all effort variants present in the current catalog. The model catalog is loaded on each run, so fuzzy search picks up newly added models automatically.

The fetcher uses Artificial Analysis' free-tier language model endpoint. An API key is required; set it in `ARTIFICIAL_ANALYSIS_API_KEY`:

```sh
export ARTIFICIAL_ANALYSIS_API_KEY="your-api-key"
python3 artificial_analysis_intelligence.py "claude sonnet"
python3 artificial_analysis_intelligence.py --json "gpt 5"
```

Omit the model argument for an interactive search prompt. If the fuzzy query matches several model families, the fetcher shows ranked choices. Effort labels in parentheses, such as `(low)`, `(medium)`, `(high)`, and `(max)`, are returned as distinct variants; the unqualified release is labeled `default`.

The index value and version come directly from the API. The free endpoint requires an API key and exposes the main score, but omits Pro-only per-benchmark data and other fields.

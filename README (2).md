# MLOps Batch Job — Rolling-Mean Trading Signal

A minimal, reproducible MLOps-style batch job. It loads a YAML config, reads
an OHLCV CSV, computes a rolling mean on `close`, derives a binary signal,
and writes structured metrics (JSON) and logs.

## What it does

1. Loads and validates `config.yaml` (`seed`, `window`, `version`).
2. Loads and validates the input CSV (checks for missing file, empty file,
   parse errors, and a required `close` column).
3. Computes a rolling mean over `close` using the configured `window`.
4. Derives a binary signal per row: `1` if `close > rolling_mean`, else `0`.
5. Writes `metrics.json` (success or error schema) and a detailed `run.log`.
6. Prints the final metrics JSON to stdout and exits `0` on success / non-zero
   on failure.

### Handling of the first `window - 1` rows

The first `window - 1` rows don't have a full window of prior data, so their
rolling mean is `NaN`. These rows are **kept** in the output (so
`rows_processed` reflects the full dataset) but their `signal` is set to
`NaN` and they are **excluded** from the `signal_rate` calculation, since
there's no valid rolling mean to compare against. This is deterministic and
documented in the code (`compute_signal` in `run.py`).

## Files

| File           | Purpose                                              |
|----------------|-------------------------------------------------------|
| `run.py`       | The batch job itself                                  |
| `config.yaml`  | Job config (`seed`, `window`, `version`)               |
| `data.csv`     | Sample OHLCV input data (10,000 rows)                  |
| `requirements.txt` | Pinned Python dependencies                        |
| `Dockerfile`   | Containerizes the job with no hard-coded paths          |
| `metrics.json` | Sample output from a successful run                    |
| `run.log`      | Sample log from a successful run                        |

## Local run

Requires Python 3.9+.

```bash
pip install -r requirements.txt

python run.py \
  --input data.csv \
  --config config.yaml \
  --output metrics.json \
  --log-file run.log
```

On success, the script prints the metrics JSON to stdout and exits with code
`0`. On failure (bad config, missing/invalid data, etc.), it still writes an
error-shaped `metrics.json`, logs the exception with a traceback to
`run.log`, and exits with a non-zero code.

### Example `metrics.json` (success)

```json
{
  "version": "v1",
  "rows_processed": 10000,
  "metric": "signal_rate",
  "value": 0.4991,
  "latency_ms": 18,
  "seed": 42,
  "status": "success"
}
```

### Example `metrics.json` (error)

```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Required column 'close' not found in input. Columns present: ['a', 'b', 'c']"
}
```

## Docker

Build and run with the exact commands used for evaluation:

```bash
docker build -t mlops-task .
docker run --rm mlops-task
```

The image bundles `data.csv` and `config.yaml`, and the entrypoint runs:

```bash
python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log
```

`run.py` never hard-codes paths — all paths are passed in via CLI flags, both
locally and inside the container. `metrics.json` and `run.log` are written
inside the container at `/app`; the container prints the final metrics JSON
to stdout, which is what `docker run --rm mlops-task` will show. To persist
the output files on the host, mount a volume, e.g.:

```bash
docker run --rm -v "$(pwd)/out:/app" mlops-task
```

## Reproducibility

Given the same `data.csv`, `config.yaml`, and `seed`, `rows_processed` and
`signal_rate` are exactly reproducible across runs (verified locally: two
consecutive runs on the same input produced an identical `signal_rate` of
`0.4991`). `latency_ms` is a wall-clock timing measurement and will vary
slightly run to run — this is expected and does not affect determinism of
the computed result.

## Error handling covered

- Missing input file
- Empty input file
- Invalid / unparseable CSV
- Missing required `close` column
- Invalid or missing YAML config structure
- Missing required config fields (`seed`, `window`, `version`)
- Wrong types for config fields (e.g., non-integer `seed`, non-positive `window`)

In every case, `metrics.json` is still written (with `status: "error"` and an
`error_message`), and the failure is logged with a full traceback in
`run.log`.

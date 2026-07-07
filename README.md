# MLOps Batch Processing Task

A minimal MLOps-style batch processing pipeline built in Python demonstrating:

- Reproducibility through YAML configuration and fixed random seed
- Observability with structured logging and machine-readable metrics
- Deployment readiness using Docker

The application reads market data from a CSV file, computes a rolling mean on the `close` price, generates binary trading signals, and writes execution metrics.

---

## Project Structure

```
mlops-task/
│
├── run.py              # Main application
├── config.yaml         # Configuration file
├── data.csv            # Input dataset
├── requirements.txt    # Python dependencies
├── Dockerfile          # Docker configuration
├── README.md           # Project documentation
├── metrics.json        # Sample output metrics
└── run.log             # Sample execution log
```

---

## Configuration

The application loads configuration from `config.yaml`.

Example:

```yaml
seed: 42
window: 5
version: "v1"
```

Configuration fields:

| Field | Description |
|--------|-------------|
| seed | Random seed for deterministic execution |
| window | Rolling mean window size |
| version | Version identifier written to metrics |

---

## Processing Pipeline

The program performs the following steps:

1. Load and validate configuration
2. Set deterministic random seed
3. Load and validate input dataset
4. Compute rolling mean on the `close` column
5. Generate binary signal

```
signal = 1 if close > rolling_mean
signal = 0 otherwise
```

The first `window - 1` rows produce NaN rolling means and are excluded from signal-rate computation.

6. Compute execution metrics
7. Write metrics to `metrics.json`
8. Write detailed execution logs to `run.log`

---

## Validation

The application validates:

- Configuration file exists
- Required config fields are present
- Input CSV exists
- CSV is readable
- CSV is not empty
- Required `close` column exists

Errors are handled gracefully and an error `metrics.json` is generated.

---

## Output

### metrics.json

Example successful output:

```json
{
  "version": "v1",
  "rows_processed": 10000,
  "metric": "signal_rate",
  "value": 0.4991,
  "latency_ms": 27,
  "seed": 42,
  "status": "success"
}
```

Example error output:

```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Description of what went wrong"
}
```

---

## Logging

Execution logs are written to `run.log`.

Logs include:

- Job start
- Configuration validation
- Random seed initialization
- Dataset loading
- Rolling mean computation
- Signal generation
- Metrics summary
- Output generation
- Job completion
- Validation or runtime errors (if any)

---

## Local Execution

### Install dependencies

```bash
pip install -r requirements.txt
```

### Run

```bash
python run.py \
    --input data.csv \
    --config config.yaml \
    --output metrics.json \
    --log-file run.log
```

---

## Docker

### Build

```bash
docker build -t mlops-task .
```

### Run

```bash
docker run --rm mlops-task
```

The container:

- Includes `data.csv` and `config.yaml`
- Produces `metrics.json`
- Produces `run.log`
- Prints the final metrics JSON to stdout
- Exits with status code **0** on success and a non-zero status on failure

---

## Sample Docker Output

```text
2026-07-07 15:41:20 | INFO | Job started
2026-07-07 15:41:20 | INFO | Config loaded + validated: seed=42, window=5, version=v1
2026-07-07 15:41:20 | INFO | Random seed set to 42
2026-07-07 15:41:20 | INFO | Rows loaded: 10000
2026-07-07 15:41:20 | INFO | Computing rolling mean with window=5
2026-07-07 15:41:20 | INFO | Generating binary signal (1 if close > rolling_mean, else 0)
2026-07-07 15:41:20 | INFO | Signal generation complete: valid_rows=9996, excluded_rows=4
2026-07-07 15:41:20 | INFO | Metrics summary: rows_processed=10000, signal_rate=0.4991, latency_ms=27
2026-07-07 15:41:20 | INFO | Metrics written to metrics.json
2026-07-07 15:41:20 | INFO | Job ended: status=success
{"version":"v1","rows_processed":10000,"metric":"signal_rate","value":0.4991,"latency_ms":27,"seed":42,"status":"success"}
```

---

## Technologies Used

- Python 3.9
- pandas
- NumPy
- PyYAML
- Docker
- Python logging

---

## Notes

- The application is fully deterministic using the configured random seed.
- No hardcoded file paths are used.
- Metrics are generated for both successful and failed executions.
- Designed as a simple production-style batch processing pipeline following basic MLOps practices.

#!/usr/bin/env python3
"""
run.py - Minimal MLOps-style batch job.

Loads config from YAML, reads an OHLCV CSV, computes a rolling mean on
`close`, derives a binary signal, and writes structured metrics + logs.

Usage:
    python run.py --input data.csv --config config.yaml \
        --output metrics.json --log-file run.log
"""

import argparse
import json
import logging
import os
import sys
import time

import numpy as np
import pandas as pd
import yaml

REQUIRED_CONFIG_KEYS = ("seed", "window", "version")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Compute a rolling-mean based binary signal from OHLCV data."
    )
    parser.add_argument("--input", required=True, help="Path to input CSV file")
    parser.add_argument("--config", required=True, help="Path to YAML config file")
    parser.add_argument("--output", required=True, help="Path to write metrics JSON")
    parser.add_argument("--log-file", required=True, help="Path to write log file")
    return parser.parse_args()


def setup_logging(log_file):
    """Configure logging to both the given log file and stdout."""
    logger = logging.getLogger("run")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file, mode="w")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stderr)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    return logger


def load_config(config_path, logger):
    """Load and validate the YAML config file."""
    if not os.path.isfile(config_path):
        raise ValueError(f"Config file not found: {config_path}")

    with open(config_path, "r") as f:
        try:
            config = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML in config file: {e}")

    if not isinstance(config, dict):
        raise ValueError("Config file must contain a top-level mapping (dict).")

    missing = [k for k in REQUIRED_CONFIG_KEYS if k not in config]
    if missing:
        raise ValueError(f"Config is missing required field(s): {missing}")

    seed = config["seed"]
    window = config["window"]
    version = config["version"]

    if not isinstance(seed, int):
        raise ValueError(f"Config field 'seed' must be an integer, got: {seed!r}")
    if not isinstance(window, int) or window < 1:
        raise ValueError(
            f"Config field 'window' must be a positive integer, got: {window!r}"
        )
    if not isinstance(version, str) or not version:
        raise ValueError(f"Config field 'version' must be a non-empty string, got: {version!r}")

    logger.info(
        f"Config loaded + validated: seed={seed}, window={window}, version={version}"
    )
    return config


def load_dataset(input_path, logger):
    """Load and validate the input CSV dataset."""
    if not os.path.isfile(input_path):
        raise ValueError(f"Input file not found: {input_path}")

    if os.path.getsize(input_path) == 0:
        raise ValueError(f"Input file is empty: {input_path}")

    try:
        df = pd.read_csv(input_path)
    except pd.errors.EmptyDataError:
        raise ValueError(f"Input file has no parseable data: {input_path}")
    except pd.errors.ParserError as e:
        raise ValueError(f"Invalid CSV format in {input_path}: {e}")

    if df.empty:
        raise ValueError(f"Input file contains no rows: {input_path}")

    if "close" not in df.columns:
        raise ValueError(
            f"Required column 'close' not found in input. Columns present: {list(df.columns)}"
        )

    if not pd.api.types.is_numeric_dtype(df["close"]):
        df["close"] = pd.to_numeric(df["close"], errors="coerce")
        if df["close"].isna().all():
            raise ValueError("Column 'close' contains no valid numeric values.")

    logger.info(f"Rows loaded: {len(df)}")
    return df


def compute_signal(df, window, logger):
    """
    Compute rolling mean on `close` and derive a binary signal.

    The first (window - 1) rows do not have a full window of prior data,
    so their rolling mean is NaN. We keep these rows in the output (so
    rows_processed reflects the full dataset) but exclude them from the
    signal / signal_rate calculation, since there is no valid rolling mean
    to compare against. This behavior is deterministic and documented here
    and in the README.
    """
    logger.info(f"Computing rolling mean with window={window}")
    df = df.copy()
    df["rolling_mean"] = df["close"].rolling(window=window).mean()

    logger.info("Generating binary signal (1 if close > rolling_mean, else 0)")
    df["signal"] = np.where(df["close"] > df["rolling_mean"], 1, 0)
    # Rows with no valid rolling mean (first window-1 rows) are excluded
    # from the signal rate calculation.
    df.loc[df["rolling_mean"].isna(), "signal"] = np.nan

    valid_signals = df["signal"].dropna()
    signal_rate = float(valid_signals.mean()) if len(valid_signals) > 0 else 0.0

    logger.info(
        f"Signal generation complete: valid_rows={len(valid_signals)}, "
        f"excluded_rows={len(df) - len(valid_signals)}"
    )
    return df, signal_rate


def write_metrics(output_path, metrics):
    with open(output_path, "w") as f:
        json.dump(metrics, f, indent=2)
        f.write("\n")


def main():
    args = parse_args()
    logger = setup_logging(args.log_file)

    start_time = time.perf_counter()
    logger.info("Job started")

    version = "unknown"

    try:
        config = load_config(args.config, logger)
        version = config["version"]

        np.random.seed(config["seed"])
        logger.info(f"Random seed set to {config['seed']}")

        df = load_dataset(args.input, logger)
        df, signal_rate = compute_signal(df, config["window"], logger)

        rows_processed = len(df)
        latency_ms = round((time.perf_counter() - start_time) * 1000)

        metrics = {
            "version": version,
            "rows_processed": rows_processed,
            "metric": "signal_rate",
            "value": round(signal_rate, 4),
            "latency_ms": latency_ms,
            "seed": config["seed"],
            "status": "success",
        }

        logger.info(
            f"Metrics summary: rows_processed={rows_processed}, "
            f"signal_rate={metrics['value']}, latency_ms={latency_ms}"
        )

        write_metrics(args.output, metrics)
        logger.info(f"Metrics written to {args.output}")
        logger.info("Job ended: status=success")

        print(json.dumps(metrics))
        return 0

    except Exception as e:
        logger.exception(f"Job failed: {e}")

        error_metrics = {
            "version": version,
            "status": "error",
            "error_message": str(e),
        }
        try:
            write_metrics(args.output, error_metrics)
            logger.info(f"Error metrics written to {args.output}")
        except Exception as write_err:
            logger.error(f"Failed to write error metrics: {write_err}")

        logger.info("Job ended: status=error")
        print(json.dumps(error_metrics))
        return 1


if __name__ == "__main__":
    sys.exit(main())

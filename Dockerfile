FROM python:3.9-slim

WORKDIR /app

# Install dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code and required inputs
COPY run.py .
COPY config.yaml .
COPY data.csv .

# Run the job with paths passed via CLI args (no hard-coded paths in run.py).
# metrics.json and run.log are written into /app inside the container.
CMD ["python", "run.py", "--input", "data.csv", "--config", "config.yaml", "--output", "metrics.json", "--log-file", "run.log"]

# Vendor Payment Guard: checkpoint API + office manager screen in one container.
# Works on Render (uses $PORT) and Hugging Face Spaces (port 7860).
FROM python:3.13-slim
WORKDIR /app
# XGBoost needs the OpenMP runtime (libgomp) on Linux
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --upgrade pip
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV CHECKPOINT_DB=/tmp/checkpoint.db
EXPOSE 7860
CMD ["sh", "-c", "uvicorn api:app --app-dir checkpoint --host 0.0.0.0 --port ${PORT:-7860}"]

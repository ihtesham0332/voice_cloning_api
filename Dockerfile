# ---------------------------
# Optimized Dockerfile for Hugging Face Space
# ---------------------------
FROM python:3.11-slim

WORKDIR /app

# Install system deps (ffmpeg + build tools only if needed)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg git curl build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (cache layer)
COPY requirements.txt .

# Upgrade pip + install requirements
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy project files after deps (so deps layer is cached)
COPY . .

# Expose FastAPI port
EXPOSE 7860

# Run FastAPI
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]

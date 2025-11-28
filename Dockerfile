FROM python:3.12-slim-trixie
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Set working directory
WORKDIR /app

# Install system dependencies for CUDA and other requirements
RUN apt-get update && apt-get install -y \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies using uv
# Note: PyTorch with CUDA will be installed from requirements
RUN uv pip install --system torch torchvision --index-url https://download.pytorch.org/whl/cu121 && \
    uv pip install --system -r requirements.txt

# Copy application code
COPY rag_server.py .

# Download embedding model at build time (for faster startup)
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

# Expose port
EXPOSE 8001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD curl -f http://localhost:8001/health || exit 1

# Run server
CMD ["uvicorn", "rag_server:app", "--host", "0.0.0.0", "--port", "8001", "--log-level", "info"]

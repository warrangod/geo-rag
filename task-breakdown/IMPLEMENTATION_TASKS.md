# Implementation Tasks: RAG System for Legacy Geospatial Code

## Overview
This document breaks down the RAG system implementation into detailed, actionable tasks. Each task includes specific commands, file contents, and validation steps.

**Target**: Index ~27,835 Python files from `/fs1/tor_project/` for semantic search
**Approach**: Remote GPU server with ChromaDB, quick start MVP

---

# PHASE 1: Core Infrastructure Setup

## Task 1.1: Create Project Directory Structure

**Objective**: Set up organized directory structure for all project files

**Steps**:
```bash
# Navigate to project root
cd /fs1/tor_project/geo-rag

# Create directory structure
mkdir -p data/chroma_data
mkdir -p logs
mkdir -p config

# Verify structure
tree -L 2 .
```

**Expected Output**:
```
/fs1/tor_project/geo-rag/
├── data/
│   └── chroma_data/
├── logs/
├── config/
├── doc/
│   ├── RAG_LEGACY_CODE_SETUP_GUIDE.md
│   └── RAG_QUICK_REFERENCE.md
├── task-breakdown/
│   ├── IMPLEMENTATION_TASKS.md
│   └── TASK_TRACKER.md
└── CLAUDE.md
```

**Validation**:
- [ ] All directories created successfully
- [ ] No permission errors

**Estimated Time**: 2 minutes

---

## Task 1.2: Create Python Requirements File

**Objective**: Define all Python dependencies for the project

**Action**: Create `requirements.txt`

**File Location**: `/fs1/tor_project/geo-rag/requirements.txt`

**File Content**:
```txt
# Web Framework
fastapi==0.109.0
uvicorn[standard]==0.27.0
pydantic==2.5.3
python-multipart==0.0.6

# Vector Database
chromadb==0.4.22

# Embeddings & ML
sentence-transformers==2.3.1
torch==2.1.2

# MCP Integration
fastmcp==0.1.0

# HTTP Client
httpx==0.26.0

# Utilities
python-dotenv==1.0.0
```

**Validation**:
```bash
# Check file was created
cat requirements.txt

# Verify syntax (should show no errors)
pip install --dry-run -r requirements.txt
```

**Estimated Time**: 3 minutes

---

## Task 1.3: Create Environment Variables Template

**Objective**: Document all configurable environment variables

**Action**: Create `.env.example`

**File Location**: `/fs1/tor_project/geo-rag/.env.example`

**File Content**:
```bash
# RAG API Server Configuration
API_HOST=0.0.0.0
API_PORT=8001

# ChromaDB Configuration
CHROMA_HOST=chromadb
CHROMA_PORT=8000
CHROMA_DATA_PATH=/data/chroma_data

# Code Repository Path
CODE_REPO_PATH=/code

# Embedding Model Configuration
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DEVICE=cuda  # or 'cpu' if no GPU
BATCH_SIZE=10

# Chunking Configuration
CHUNK_SIZE=1000
CHUNK_OVERLAP=100

# File Processing
MAX_FILE_SIZE_MB=5
SKIP_LARGE_FILES=true

# Logging
LOG_LEVEL=INFO
LOG_FILE=/logs/rag_server.log
```

**Validation**:
```bash
# Check file exists
ls -la .env.example

# Create actual .env from template
cp .env.example .env
```

**Estimated Time**: 5 minutes

---

## Task 1.4: Create Docker Compose Configuration

**Objective**: Define multi-service Docker setup with ChromaDB and RAG API

**Action**: Create `docker-compose.yml`

**File Location**: `/fs1/tor_project/geo-rag/docker-compose.yml`

**File Content**:
```yaml
version: '3.8'

services:
  # ChromaDB Vector Database
  chromadb:
    image: chromadb/chroma:latest
    container_name: geo-rag-chromadb
    ports:
      - "8000:8000"
    volumes:
      - ./data/chroma_data:/chroma/chroma
    environment:
      - IS_PERSISTENT=TRUE
      - ANONYMIZED_TELEMETRY=FALSE
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/v1/heartbeat"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped
    networks:
      - rag-network

  # RAG API Server
  rag-api:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: geo-rag-api
    ports:
      - "8001:8001"
    env_file:
      - .env
    volumes:
      # Mount entire tor_project for code access
      - /fs1/tor_project:/code:ro
      # Mount logs
      - ./logs:/logs
    depends_on:
      chromadb:
        condition: service_healthy
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8001/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    restart: unless-stopped
    networks:
      - rag-network

networks:
  rag-network:
    driver: bridge

volumes:
  chroma_data:
```

**Validation**:
```bash
# Validate docker-compose syntax
docker-compose config

# Check for errors (should show parsed config)
```

**Estimated Time**: 10 minutes

---

## Task 1.5: Create Dockerfile for RAG API Server

**Objective**: Build Docker image for FastAPI server with GPU support

**Action**: Create `Dockerfile`

**File Location**: `/fs1/tor_project/geo-rag/Dockerfile`

**File Content**:
```dockerfile
FROM pytorch/pytorch:2.1.2-cuda12.1-cudnn8-runtime

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY rag_server.py .

# Download embedding model at build time (optional, for faster startup)
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

# Expose port
EXPOSE 8001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD curl -f http://localhost:8001/health || exit 1

# Run server
CMD ["uvicorn", "rag_server:app", "--host", "0.0.0.0", "--port", "8001", "--log-level", "info"]
```

**Validation**:
```bash
# Validate Dockerfile syntax
docker build --no-cache -t geo-rag-api-test -f Dockerfile . --dry-run 2>&1 | grep -i error

# If no errors, proceed
```

**Estimated Time**: 5 minutes

---

## Task 1.6: Implement RAG API Server

**Objective**: Create FastAPI server with indexing and search endpoints

**Action**: Create `rag_server.py`

**File Location**: `/fs1/tor_project/geo-rag/rag_server.py`

**File Content**:
```python
#!/usr/bin/env python3
"""
RAG API Server for Legacy Code Search
GPU-accelerated semantic search for geospatial/satellite processing code
"""

import os
import logging
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

import torch
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer
import chromadb
from chromadb.config import Settings

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.getenv("LOG_FILE", "/logs/rag_server.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="GeoRAG API",
    description="Semantic search for legacy geospatial code",
    version="1.0.0"
)

# Add CORS middleware for network access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration from environment
CHROMA_HOST = os.getenv("CHROMA_HOST", "localhost")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
CODE_REPO_PATH = os.getenv("CODE_REPO_PATH", "/code")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cuda" if torch.cuda.is_available() else "cpu")
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "10"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "5"))

# Geospatial domain patterns
GEO_PATTERNS = {
    'vegetation_indices': ['NDVI', 'EVI', 'SAVI', 'NDWI', 'GNDVI', 'NDRE'],
    'sensors': ['Sentinel-1', 'Sentinel-2', 'Landsat-8', 'Landsat-9', 'MODIS', 'SAR'],
    'ml_models': ['CNN', 'LSTM', 'RandomForest', 'XGBoost', 'SVM', 'ResNet'],
    'gee_markers': ['ee.', 'ee.Image', 'ee.ImageCollection', 'Earth Engine'],
    'temporal': ['time series', 'temporal', 'dateRange', 'filterDate', 'timeSeries']
}

# Global variables
embedding_model = None
chroma_client = None


@app.on_event("startup")
async def startup_event():
    """Initialize models and connections on startup"""
    global embedding_model, chroma_client

    logger.info("Starting GeoRAG API Server...")
    logger.info(f"Device: {EMBEDDING_DEVICE}")
    logger.info(f"ChromaDB: {CHROMA_HOST}:{CHROMA_PORT}")

    # Initialize embedding model
    logger.info(f"Loading embedding model: {EMBEDDING_MODEL}")
    embedding_model = SentenceTransformer(EMBEDDING_MODEL, device=EMBEDDING_DEVICE)
    logger.info(f"Embedding model loaded on {EMBEDDING_DEVICE}")

    # Connect to ChromaDB
    try:
        chroma_client = chromadb.HttpClient(
            host=CHROMA_HOST,
            port=CHROMA_PORT
        )
        # Test connection
        chroma_client.heartbeat()
        logger.info("Connected to ChromaDB successfully")
    except Exception as e:
        logger.error(f"Failed to connect to ChromaDB: {e}")
        raise


# Pydantic models
class IndexRequest(BaseModel):
    directory: str = Field(..., description="Directory path to index (relative to /code)")
    collection_name: str = Field("codebase", description="Name for the collection")
    file_extensions: List[str] = Field([".py"], description="File extensions to index")


class SearchRequest(BaseModel):
    query: str = Field(..., description="Search query")
    collection_name: str = Field("codebase", description="Collection to search")
    top_k: int = Field(5, description="Number of results to return", ge=1, le=50)


class SearchResult(BaseModel):
    content: str
    file_path: str
    start_line: int
    end_line: int
    score: float
    metadata: Dict


class HealthResponse(BaseModel):
    status: str
    gpu_available: bool
    gpu_name: Optional[str]
    chromadb_connected: bool
    embedding_model: str
    device: str


def extract_geo_metadata(content: str) -> Dict:
    """Extract geospatial-specific metadata from code content"""
    metadata = {
        'is_gee': False,
        'sensors': [],
        'indices': [],
        'ml_components': [],
        'has_temporal': False
    }

    # Check for GEE code
    metadata['is_gee'] = any(marker in content for marker in GEO_PATTERNS['gee_markers'])

    # Detect sensors
    for sensor in GEO_PATTERNS['sensors']:
        if sensor in content:
            metadata['sensors'].append(sensor)

    # Detect vegetation indices
    for idx in GEO_PATTERNS['vegetation_indices']:
        if idx in content:
            metadata['indices'].append(idx)

    # Detect ML models
    for model in GEO_PATTERNS['ml_models']:
        if model in content:
            metadata['ml_components'].append(model)

    # Detect temporal processing
    metadata['has_temporal'] = any(
        pattern in content for pattern in GEO_PATTERNS['temporal']
    )

    return metadata


def chunk_code(content: str, file_path: str, chunk_size: int, overlap: int) -> List[Dict]:
    """
    Split code into chunks with overlap, preserving line structure

    Args:
        content: File content
        file_path: Path to file
        chunk_size: Maximum characters per chunk
        overlap: Characters to overlap between chunks

    Returns:
        List of chunk dictionaries with metadata
    """
    lines = content.split('\n')
    chunks = []
    current_chunk = []
    current_size = 0
    chunk_index = 0
    start_line = 1

    for line_num, line in enumerate(lines, 1):
        current_chunk.append(line)
        current_size += len(line) + 1  # +1 for newline

        if current_size >= chunk_size:
            chunk_text = '\n'.join(current_chunk)
            end_line = line_num

            # Extract geo metadata
            geo_meta = extract_geo_metadata(chunk_text)

            chunks.append({
                'text': chunk_text,
                'file_path': file_path,
                'chunk_index': chunk_index,
                'start_line': start_line,
                'end_line': end_line,
                'size': current_size,
                **geo_meta
            })

            # Calculate overlap lines
            overlap_lines = int(len(current_chunk) * (overlap / chunk_size))
            current_chunk = current_chunk[-overlap_lines:] if overlap_lines > 0 else []
            current_size = sum(len(line) + 1 for line in current_chunk)
            start_line = line_num - len(current_chunk) + 1
            chunk_index += 1

    # Add remaining chunk
    if current_chunk:
        chunk_text = '\n'.join(current_chunk)
        geo_meta = extract_geo_metadata(chunk_text)

        chunks.append({
            'text': chunk_text,
            'file_path': file_path,
            'chunk_index': chunk_index,
            'start_line': start_line,
            'end_line': len(lines),
            'size': current_size,
            **geo_meta
        })

    return chunks


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint with system info"""
    gpu_name = None
    if torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)

    chromadb_connected = False
    try:
        chroma_client.heartbeat()
        chromadb_connected = True
    except:
        pass

    return HealthResponse(
        status="healthy" if chromadb_connected else "degraded",
        gpu_available=torch.cuda.is_available(),
        gpu_name=gpu_name,
        chromadb_connected=chromadb_connected,
        embedding_model=EMBEDDING_MODEL,
        device=EMBEDDING_DEVICE
    )


@app.get("/collections")
async def list_collections():
    """List all indexed collections"""
    try:
        collections = chroma_client.list_collections()

        result = []
        for coll in collections:
            result.append({
                "name": coll.name,
                "count": coll.count(),
                "metadata": coll.metadata or {}
            })

        return {"collections": result, "total": len(result)}

    except Exception as e:
        logger.error(f"Error listing collections: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/index")
async def index_codebase(request: IndexRequest, background_tasks: BackgroundTasks):
    """
    Index a codebase directory

    This endpoint processes files in batches for memory efficiency
    """
    try:
        # Construct full path
        full_path = Path(CODE_REPO_PATH) / request.directory.lstrip('/')

        if not full_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Directory not found: {full_path}"
            )

        logger.info(f"Starting indexing: {full_path}")
        logger.info(f"Collection: {request.collection_name}")

        # Get or create collection
        try:
            collection = chroma_client.get_collection(request.collection_name)
            logger.info(f"Using existing collection: {request.collection_name}")
        except:
            collection = chroma_client.create_collection(
                name=request.collection_name,
                metadata={
                    "description": f"Code from {request.directory}",
                    "created_at": datetime.now().isoformat(),
                    "source_path": str(full_path)
                }
            )
            logger.info(f"Created new collection: {request.collection_name}")

        # Collect files
        code_files = []
        for ext in request.file_extensions:
            code_files.extend(full_path.rglob(f'*{ext}'))

        logger.info(f"Found {len(code_files)} files to process")

        total_chunks = 0
        total_files = 0
        skipped_files = 0
        max_size_bytes = MAX_FILE_SIZE_MB * 1024 * 1024

        # Process in batches
        for i, file_path in enumerate(code_files):
            try:
                # Skip large files
                file_size = file_path.stat().st_size
                if file_size > max_size_bytes:
                    logger.warning(f"Skipping large file ({file_size/1024/1024:.1f}MB): {file_path}")
                    skipped_files += 1
                    continue

                # Read file
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()

                # Skip empty files
                if not content.strip():
                    continue

                # Chunk the file
                chunks = chunk_code(content, str(file_path), CHUNK_SIZE, CHUNK_OVERLAP)

                if not chunks:
                    continue

                # Generate embeddings
                chunk_texts = [c['text'] for c in chunks]
                embeddings = embedding_model.encode(
                    chunk_texts,
                    show_progress_bar=False,
                    batch_size=32
                )

                # Prepare data for ChromaDB
                ids = [f"{file_path.name}_{c['chunk_index']}_{hash(str(file_path))}" for c in chunks]
                metadatas = [
                    {
                        'file_path': c['file_path'],
                        'chunk_index': c['chunk_index'],
                        'start_line': c['start_line'],
                        'end_line': c['end_line'],
                        'language': 'python',
                        'is_gee': c['is_gee'],
                        'sensors': ','.join(c['sensors']),
                        'indices': ','.join(c['indices']),
                        'ml_components': ','.join(c['ml_components']),
                        'has_temporal': c['has_temporal']
                    }
                    for c in chunks
                ]

                # Add to collection
                collection.add(
                    embeddings=embeddings.tolist(),
                    documents=chunk_texts,
                    metadatas=metadatas,
                    ids=ids
                )

                total_chunks += len(chunks)
                total_files += 1

                # Log progress
                if (i + 1) % BATCH_SIZE == 0:
                    logger.info(f"Progress: {i+1}/{len(code_files)} files, {total_chunks} chunks")

            except Exception as e:
                logger.error(f"Error processing {file_path}: {e}")
                continue

        result = {
            "status": "success",
            "collection": request.collection_name,
            "files_processed": total_files,
            "files_skipped": skipped_files,
            "total_chunks": total_chunks,
            "directory": str(full_path)
        }

        logger.info(f"Indexing complete: {result}")
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Indexing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/search", response_model=List[SearchResult])
async def search_code(request: SearchRequest):
    """
    Search for relevant code using semantic similarity
    """
    try:
        # Get collection
        try:
            collection = chroma_client.get_collection(request.collection_name)
        except:
            raise HTTPException(
                status_code=404,
                detail=f"Collection not found: {request.collection_name}"
            )

        # Generate query embedding
        query_embedding = embedding_model.encode([request.query])[0]

        # Search
        results = collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=request.top_k
        )

        if not results['documents'] or not results['documents'][0]:
            return []

        # Format results
        search_results = []
        for doc, metadata, distance in zip(
            results['documents'][0],
            results['metadatas'][0],
            results['distances'][0]
        ):
            search_results.append(SearchResult(
                content=doc,
                file_path=metadata['file_path'],
                start_line=metadata['start_line'],
                end_line=metadata['end_line'],
                score=1 - distance,  # Convert distance to similarity score
                metadata={
                    'language': metadata.get('language', 'python'),
                    'is_gee': metadata.get('is_gee', False),
                    'sensors': metadata.get('sensors', '').split(',') if metadata.get('sensors') else [],
                    'indices': metadata.get('indices', '').split(',') if metadata.get('indices') else [],
                    'ml_components': metadata.get('ml_components', '').split(',') if metadata.get('ml_components') else [],
                    'has_temporal': metadata.get('has_temporal', False)
                }
            ))

        logger.info(f"Search completed: '{request.query}' -> {len(search_results)} results")
        return search_results

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001, log_level="info")
```

**Validation**:
```bash
# Check syntax
python -m py_compile rag_server.py

# Check imports (if packages installed)
python -c "import fastapi, chromadb, sentence_transformers; print('OK')"
```

**Estimated Time**: 45 minutes

---

## Task 1.7: Implement MCP Client for Claude Code

**Objective**: Create MCP client to connect Claude Code to RAG API

**Action**: Create `mcp_client.py`

**File Location**: `/fs1/tor_project/geo-rag/mcp_client.py`

**File Content**:
```python
#!/usr/bin/env python3
"""
MCP Client for GeoRAG System
Connects Claude Code to the RAG API server for semantic code search
"""

import os
import logging
import asyncio
from typing import Optional

import httpx
from fastmcp import FastMCP

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
RAG_SERVER_URL = os.getenv("RAG_SERVER_URL", "http://localhost:8001")
REQUEST_TIMEOUT = 300.0  # 5 minutes for indexing operations

# Initialize MCP server
mcp = FastMCP("geo-rag")


@mcp.tool()
async def index_codebase(
    directory: str,
    collection: str = "codebase"
) -> str:
    """
    Index a codebase directory for semantic search

    Args:
        directory: Path to directory (relative to /code in server, or absolute path like 'doae_drought_project')
        collection: Name for the collection (default: codebase)

    Returns:
        Status message with indexing statistics

    Examples:
        - index_codebase("doae_drought_project", "drought")
        - index_codebase("sugarcane_burn_scars", "burnscars")
        - index_codebase(".", "full_codebase")  # Index all
    """
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        try:
            logger.info(f"Indexing {directory} into collection '{collection}'")

            response = await client.post(
                f"{RAG_SERVER_URL}/index",
                json={
                    "directory": directory,
                    "collection_name": collection,
                    "file_extensions": [".py"]
                }
            )

            if response.status_code == 200:
                data = response.json()
                return (
                    f"✅ Indexing complete!\n\n"
                    f"**Collection**: {data['collection']}\n"
                    f"**Files processed**: {data['files_processed']}\n"
                    f"**Files skipped**: {data['files_skipped']}\n"
                    f"**Total chunks**: {data['total_chunks']}\n"
                    f"**Directory**: {data['directory']}\n"
                )
            else:
                error_detail = response.json().get('detail', response.text)
                return f"❌ Indexing failed: {error_detail}"

        except httpx.TimeoutException:
            return "❌ Request timeout - indexing may still be in progress on server"
        except Exception as e:
            logger.error(f"Indexing error: {e}")
            return f"❌ Error: {str(e)}"


@mcp.tool()
async def search_code(
    query: str,
    collection: str = "codebase",
    top_k: int = 5
) -> str:
    """
    Search for relevant code using semantic similarity

    Args:
        query: Natural language search query
        collection: Collection name to search (default: codebase)
        top_k: Number of results to return (default: 5, max: 50)

    Returns:
        Formatted search results with code snippets

    Examples:
        - search_code("NDVI calculation from Sentinel-2")
        - search_code("CNN LSTM model for time series", "drought", 10)
        - search_code("Earth Engine reducer for temporal aggregation")
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            logger.info(f"Searching: '{query}' in '{collection}'")

            response = await client.post(
                f"{RAG_SERVER_URL}/search",
                json={
                    "query": query,
                    "collection_name": collection,
                    "top_k": min(top_k, 50)  # Cap at 50
                }
            )

            if response.status_code == 200:
                results = response.json()

                if not results:
                    return f"No results found for: '{query}'"

                # Format results
                output = f"🔍 Found {len(results)} results for: **{query}**\n\n"

                for i, result in enumerate(results, 1):
                    metadata = result['metadata']
                    score_pct = result['score'] * 100

                    output += f"### Result {i} (Relevance: {score_pct:.1f}%)\n\n"
                    output += f"**File**: `{result['file_path']}`\n"
                    output += f"**Lines**: {result['start_line']}-{result['end_line']}\n"

                    # Add geospatial metadata if present
                    if metadata.get('is_gee'):
                        output += f"**Contains**: Earth Engine code\n"
                    if metadata.get('sensors'):
                        sensors = [s for s in metadata['sensors'] if s]
                        if sensors:
                            output += f"**Sensors**: {', '.join(sensors)}\n"
                    if metadata.get('indices'):
                        indices = [idx for idx in metadata['indices'] if idx]
                        if indices:
                            output += f"**Indices**: {', '.join(indices)}\n"
                    if metadata.get('ml_components'):
                        ml = [m for m in metadata['ml_components'] if m]
                        if ml:
                            output += f"**ML Models**: {', '.join(ml)}\n"

                    output += f"\n```python\n{result['content']}\n```\n\n"
                    output += "---\n\n"

                return output

            elif response.status_code == 404:
                return f"❌ Collection '{collection}' not found. Use list_collections to see available collections."
            else:
                error_detail = response.json().get('detail', response.text)
                return f"❌ Search failed: {error_detail}"

        except Exception as e:
            logger.error(f"Search error: {e}")
            return f"❌ Error: {str(e)}"


@mcp.tool()
async def list_collections() -> str:
    """
    List all indexed code collections

    Returns:
        List of collection names with statistics
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(f"{RAG_SERVER_URL}/collections")

            if response.status_code == 200:
                data = response.json()
                collections = data['collections']

                if not collections:
                    return "No collections found. Use index_codebase to create one."

                output = f"📚 Found {data['total']} collection(s):\n\n"

                for coll in collections:
                    output += f"**{coll['name']}**\n"
                    output += f"  - Chunks: {coll['count']}\n"

                    metadata = coll.get('metadata', {})
                    if 'description' in metadata:
                        output += f"  - Description: {metadata['description']}\n"
                    if 'source_path' in metadata:
                        output += f"  - Source: {metadata['source_path']}\n"
                    if 'created_at' in metadata:
                        output += f"  - Created: {metadata['created_at']}\n"

                    output += "\n"

                return output
            else:
                return f"❌ Error: {response.text}"

        except Exception as e:
            logger.error(f"Error listing collections: {e}")
            return f"❌ Error: {str(e)}"


@mcp.tool()
async def check_server_status() -> str:
    """
    Check RAG server health and configuration

    Returns:
        Server status information
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(f"{RAG_SERVER_URL}/health")

            if response.status_code == 200:
                health = response.json()

                output = f"🏥 **RAG Server Status**\n\n"
                output += f"**Status**: {health['status']}\n"
                output += f"**GPU Available**: {'✅ Yes' if health['gpu_available'] else '❌ No'}\n"

                if health.get('gpu_name'):
                    output += f"**GPU**: {health['gpu_name']}\n"

                output += f"**ChromaDB**: {'✅ Connected' if health['chromadb_connected'] else '❌ Disconnected'}\n"
                output += f"**Embedding Model**: {health['embedding_model']}\n"
                output += f"**Device**: {health['device']}\n"

                return output
            else:
                return f"❌ Server unhealthy: {response.text}"

        except httpx.ConnectError:
            return f"❌ Cannot connect to RAG server at {RAG_SERVER_URL}\n\nMake sure the server is running:\n  docker-compose up -d"
        except Exception as e:
            return f"❌ Error: {str(e)}"


if __name__ == "__main__":
    logger.info(f"Starting MCP client for GeoRAG")
    logger.info(f"RAG Server URL: {RAG_SERVER_URL}")
    mcp.run()
```

**Validation**:
```bash
# Check syntax
python -m py_compile mcp_client.py

# Make executable
chmod +x mcp_client.py
```

**Estimated Time**: 30 minutes

---

## Task 1.8: Create MCP Configuration Examples

**Objective**: Provide configuration templates for Claude Code integration

**Action**: Create `.mcp.json.example`

**File Location**: `/fs1/tor_project/geo-rag/.mcp.json.example`

**File Content**:
```json
{
  "mcpServers": {
    "geo-rag": {
      "command": "python",
      "args": [
        "/fs1/tor_project/geo-rag/mcp_client.py"
      ],
      "env": {
        "RAG_SERVER_URL": "http://localhost:8001"
      }
    }
  }
}
```

**Instructions for Users**:
Create a separate file `CONFIG_INSTRUCTIONS.md`:

**File Location**: `/fs1/tor_project/geo-rag/doc/CONFIG_INSTRUCTIONS.md`

**File Content**:
```markdown
# Configuration Instructions

## For Local Machine (GPU Server)

If using Claude Code on the same machine as the RAG server:

1. Copy the example configuration:
   ```bash
   cp .mcp.json.example ~/.config/claude-code/.mcp.json
   ```

2. Update the path to absolute path:
   ```json
   {
     "mcpServers": {
       "geo-rag": {
         "command": "python",
         "args": ["/fs1/tor_project/geo-rag/mcp_client.py"],
         "env": {
           "RAG_SERVER_URL": "http://localhost:8001"
         }
       }
     }
   }
   ```

## For Remote Client Machines

If using Claude Code on a different machine:

1. Copy `mcp_client.py` to client machine

2. Install dependencies on client:
   ```bash
   pip install fastmcp httpx
   ```

3. Create `.mcp.json` in Claude Code config:
   ```json
   {
     "mcpServers": {
       "geo-rag": {
         "command": "python",
         "args": ["/path/to/mcp_client.py"],
         "env": {
           "RAG_SERVER_URL": "http://<GPU_SERVER_IP>:8001"
         }
       }
     }
   }
   ```

4. Test connection:
   ```bash
   python /path/to/mcp_client.py
   # In Claude Code: "Check RAG server status"
   ```

## Verifying Configuration

In Claude Code, you should see the following tools available:
- `index_codebase`
- `search_code`
- `list_collections`
- `check_server_status`

Test with: "Check RAG server status"
```

**Estimated Time**: 10 minutes

---

## Task 1.9: Create .gitignore File

**Objective**: Prevent committing sensitive/generated files

**Action**: Create `.gitignore`

**File Location**: `/fs1/tor_project/geo-rag/.gitignore`

**File Content**:
```
# Environment
.env
*.env
!.env.example

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
ENV/

# Data & Logs
data/
logs/
*.log

# IDE
.vscode/
.idea/
*.swp
*.swo

# Docker
docker-compose.override.yml

# MCP Config (contains paths)
.mcp.json

# OS
.DS_Store
Thumbs.db
```

**Estimated Time**: 3 minutes

---

## Task 1.10: Build and Start Docker Services

**Objective**: Build images and start all services

**Steps**:
```bash
cd /fs1/tor_project/geo-rag

# Build the RAG API image
docker-compose build --no-cache

# Start services in detached mode
docker-compose up -d

# Monitor logs
docker-compose logs -f
```

**Expected Output**:
```
[+] Running 2/2
 ✔ Container geo-rag-chromadb  Started
 ✔ Container geo-rag-api       Started
```

**Validation**:
```bash
# Check running containers
docker ps

# Should show:
# - geo-rag-chromadb (port 8000)
# - geo-rag-api (port 8001)

# Check health
curl http://localhost:8001/health

# Expected response:
# {"status":"healthy","gpu_available":true,"gpu_name":"...","chromadb_connected":true,...}
```

**Troubleshooting**:
```bash
# If containers don't start:
docker-compose logs chromadb
docker-compose logs rag-api

# Check GPU access
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi

# Restart services
docker-compose restart
```

**Estimated Time**: 15 minutes (including build time)

**Validation Checklist**:
- [ ] ChromaDB container running
- [ ] RAG API container running
- [ ] GPU detected in health check
- [ ] ChromaDB connection successful
- [ ] No errors in logs

---

# PHASE 2: Testing & Initial Indexing

## Task 2.1: Test ChromaDB Connection

**Objective**: Verify ChromaDB is accessible and working

**Steps**:
```bash
# Test ChromaDB heartbeat
curl http://localhost:8000/api/v1/heartbeat

# Expected: timestamp response

# List collections (should be empty initially)
curl http://localhost:8000/api/v1/collections

# Expected: []
```

**Validation**:
- [ ] ChromaDB responds to heartbeat
- [ ] Can list collections (even if empty)

**Estimated Time**: 2 minutes

---

## Task 2.2: Test RAG API Health

**Objective**: Verify RAG API server is fully operational

**Steps**:
```bash
# Check health endpoint
curl http://localhost:8001/health | python -m json.tool

# Expected output:
# {
#   "status": "healthy",
#   "gpu_available": true,
#   "gpu_name": "NVIDIA ...",
#   "chromadb_connected": true,
#   "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
#   "device": "cuda"
# }

# List collections (should be empty)
curl http://localhost:8001/collections | python -m json.tool
```

**Validation Checklist**:
- [ ] Status is "healthy"
- [ ] GPU is available and detected
- [ ] ChromaDB is connected
- [ ] Device is "cuda" (not "cpu")

**Estimated Time**: 3 minutes

---

## Task 2.3: Index Small Test Dataset

**Objective**: Test indexing with a small project before full codebase

**Test Directory**: `doae_drought_project` (~12 Python files)

**Steps**:
```bash
# Start indexing
curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": "doae_drought_project",
    "collection_name": "test_drought",
    "file_extensions": [".py"]
  }' | python -m json.tool

# Monitor logs for progress
docker-compose logs -f rag-api
```

**Expected Output**:
```json
{
  "status": "success",
  "collection": "test_drought",
  "files_processed": 12,
  "files_skipped": 0,
  "total_chunks": 50-100,
  "directory": "/code/doae_drought_project"
}
```

**Validation**:
```bash
# Verify collection was created
curl http://localhost:8001/collections | python -m json.tool

# Should show test_drought collection with chunk count
```

**Estimated Time**: 5-10 minutes (depends on file size)

**Validation Checklist**:
- [ ] Indexing completed successfully
- [ ] No errors in logs
- [ ] Collection appears in collection list
- [ ] Chunk count > 0

---

## Task 2.4: Test Search Functionality

**Objective**: Verify semantic search is working correctly

**Test Queries**:

**Query 1: NDVI Calculation**
```bash
curl -X POST http://localhost:8001/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "NDVI calculation from Sentinel-2",
    "collection_name": "test_drought",
    "top_k": 3
  }' | python -m json.tool
```

**Query 2: Model Training**
```bash
curl -X POST http://localhost:8001/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "machine learning model training",
    "collection_name": "test_drought",
    "top_k": 3
  }' | python -m json.tool
```

**Query 3: Data Pipeline**
```bash
curl -X POST http://localhost:8001/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "data preprocessing pipeline",
    "collection_name": "test_drought",
    "top_k": 5
  }' | python -m json.tool
```

**Expected Response Format**:
```json
[
  {
    "content": "...(code snippet)...",
    "file_path": "/code/doae_drought_project/src/...",
    "start_line": 45,
    "end_line": 89,
    "score": 0.85,
    "metadata": {
      "language": "python",
      "is_gee": true,
      "sensors": ["Sentinel-2"],
      "indices": ["NDVI"],
      "ml_components": [],
      "has_temporal": true
    }
  }
]
```

**Validation Checklist**:
- [ ] Search returns results
- [ ] Results are relevant to query
- [ ] Scores are reasonable (0.5-1.0)
- [ ] Metadata is extracted correctly
- [ ] File paths are correct

**Estimated Time**: 10 minutes

---

## Task 2.5: Configure MCP Client for Claude Code

**Objective**: Enable Claude Code to use RAG tools

**Steps**:

**Step 1: Install MCP client dependencies** (if not in container)
```bash
pip install fastmcp httpx
```

**Step 2: Test MCP client standalone**
```bash
cd /fs1/tor_project/geo-rag

# Test direct execution
python mcp_client.py

# Should start without errors
# Press Ctrl+C to stop
```

**Step 3: Create Claude Code configuration**
```bash
# Find Claude Code config directory
# Usually: ~/.config/claude-code/

# Copy example config
cp .mcp.json.example ~/.config/claude-code/.mcp.json

# Edit if needed (verify paths are absolute)
```

**Step 4: Restart Claude Code**
```bash
# Restart Claude Code to load new MCP server
# The geo-rag tools should now be available
```

**Validation in Claude Code**:
1. Start Claude Code
2. Type: "Check RAG server status"
3. Should see server health information
4. Type: "List collections"
5. Should see "test_drought" collection

**Estimated Time**: 10 minutes

**Validation Checklist**:
- [ ] MCP client runs without errors
- [ ] Claude Code detects geo-rag tools
- [ ] Can execute check_server_status
- [ ] Can execute list_collections

---

## Task 2.6: Test Complete Workflow via Claude Code

**Objective**: End-to-end test of RAG system through Claude Code

**Test Workflow**:

**Test 1: Check Status**
```
In Claude Code: "Check the RAG server status"
```

Expected: Health check response with GPU info

**Test 2: List Collections**
```
In Claude Code: "List all indexed collections"
```

Expected: Shows test_drought collection

**Test 3: Search for Code**
```
In Claude Code: "Search for NDVI calculations in the test_drought collection"
```

Expected: Returns relevant code snippets with file paths

**Test 4: More Specific Search**
```
In Claude Code: "Find all functions that use Sentinel-2 data in test_drought"
```

Expected: Semantic search finds Sentinel-2 related code

**Validation Checklist**:
- [ ] All commands work in Claude Code
- [ ] Results are formatted properly
- [ ] Can navigate to source files from results
- [ ] Geospatial metadata is shown

**Estimated Time**: 15 minutes

---

# PHASE 3: Full Codebase Indexing

## Task 3.1: Plan Collection Strategy

**Objective**: Decide on collection organization for ~27,835 files

**Recommended Strategy**: Multiple collections by project

**Collections to Create**:
1. `doae_drought` - Drought prediction project
2. `sugarcane_burn` - Burn scars detection
3. `sugarcane_classify` - Sugarcane classification
4. `model_foresttype` - Forest type modeling
5. `tor_full_codebase` - All projects combined (optional)

**Rationale**:
- Faster, more relevant searches within specific domains
- Can search across all collections if needed
- Easier to update individual projects

**Alternative**: Single collection `tor_codebase` for everything

**Decision Point**: Discuss with team

**Estimated Time**: 5 minutes (planning)

---

## Task 3.2: Index Major Projects Individually

**Objective**: Index each major project into separate collections

**Project 1: DOAE Drought Project**
```bash
curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": "doae_drought_project",
    "collection_name": "doae_drought",
    "file_extensions": [".py"]
  }'
```

Expected: ~12 files, ~50-100 chunks
Estimated time: 2-5 minutes

**Project 2: Sugarcane Burn Scars**
```bash
curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": "sugarcane_burn_scars",
    "collection_name": "sugarcane_burn",
    "file_extensions": [".py"]
  }'
```

Expected: ~15-20 files
Estimated time: 3-7 minutes

**Project 3: Sugarcane Classification**
```bash
curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": "sugarcane_classification",
    "collection_name": "sugarcane_classify",
    "file_extensions": [".py"]
  }'
```

Expected: ~10-15 files
Estimated time: 3-5 minutes

**Project 4: Forest Type Model**
```bash
curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": "model_foresttype",
    "collection_name": "model_foresttype",
    "file_extensions": [".py"]
  }'
```

Expected: ~40-50 files (largest project from sample)
Estimated time: 10-15 minutes

**Monitoring**:
```bash
# Watch progress in logs
docker-compose logs -f rag-api

# Check ChromaDB size
du -sh data/chroma_data/
```

**Estimated Time**: 30-45 minutes total

---

## Task 3.3: Index Full Codebase (Optional)

**Objective**: Create comprehensive collection with all code

**Warning**: This will take 2-4 hours with ~27,835 files

**Command**:
```bash
# Index everything from /code (maps to /fs1/tor_project/)
curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": ".",
    "collection_name": "tor_full_codebase",
    "file_extensions": [".py"]
  }'

# Monitor in background
docker-compose logs -f rag-api | tee full_index.log
```

**Expected**:
- Files: ~27,835
- Chunks: ~150,000-200,000
- Time: 2-4 hours
- Disk: ~5-10 GB

**Monitoring Script**:
```bash
#!/bin/bash
# Save as monitor_indexing.sh

echo "Monitoring indexing progress..."
echo "Press Ctrl+C to stop monitoring"
echo ""

while true; do
  clear
  echo "=== RAG Indexing Monitor ==="
  echo ""
  echo "Container Stats:"
  docker stats --no-stream geo-rag-api | tail -n 1
  echo ""
  echo "ChromaDB Size:"
  du -sh data/chroma_data/
  echo ""
  echo "Latest Log Entries:"
  docker-compose logs --tail=5 rag-api | grep -E "(Progress|Indexing|Error)"
  echo ""
  sleep 10
done
```

**Estimated Time**: 2-4 hours (mostly passive)

**Validation**:
```bash
# After completion, verify
curl http://localhost:8001/collections | python -m json.tool

# Should show tor_full_codebase with ~150K+ chunks
```

---

## Task 3.4: Verify All Collections

**Objective**: Ensure all collections are properly indexed

**Verification Script**:
```bash
#!/bin/bash
# Save as verify_collections.sh

echo "=== Collection Verification Report ==="
echo ""

# Get collections
collections=$(curl -s http://localhost:8001/collections | python -c "import sys, json; data=json.load(sys.stdin); print('\n'.join([c['name'] for c in data['collections']]))")

for collection in $collections; do
  echo "Collection: $collection"

  # Test search
  result=$(curl -s -X POST http://localhost:8001/search \
    -H "Content-Type: application/json" \
    -d "{\"query\": \"function\", \"collection_name\": \"$collection\", \"top_k\": 1}")

  if echo "$result" | grep -q "file_path"; then
    echo "  ✅ Search working"
  else
    echo "  ❌ Search failed"
  fi

  echo ""
done

echo "=== End Report ==="
```

**Run Verification**:
```bash
chmod +x verify_collections.sh
./verify_collections.sh
```

**Expected Output**: All collections should show "✅ Search working"

**Estimated Time**: 10 minutes

---

# PHASE 4: Network Access & Documentation

## Task 4.1: Configure Network Access

**Objective**: Allow other machines to access the RAG API

**Current Status**: API already binds to 0.0.0.0:8001 (accessible from network)

**Steps**:

**Step 1: Find server IP**
```bash
# Get server IP
hostname -I | awk '{print $1}'

# Or
ip addr show | grep "inet " | grep -v 127.0.0.1
```

**Step 2: Test from another machine**
```bash
# From client machine
curl http://<SERVER_IP>:8001/health

# Should return health status
```

**Step 3: Open firewall if needed**
```bash
# Ubuntu/Debian
sudo ufw allow 8001/tcp

# Or iptables
sudo iptables -A INPUT -p tcp --dport 8001 -j ACCEPT
```

**Security Note**: For production, add authentication (see Task 4.5)

**Estimated Time**: 10 minutes

---

## Task 4.2: Setup Client Machine Configuration

**Objective**: Configure Claude Code on other machines to use RAG

**On Client Machine**:

**Step 1: Install dependencies**
```bash
pip install fastmcp httpx
```

**Step 2: Copy MCP client**
```bash
# From server, copy mcp_client.py to client
scp user@<SERVER_IP>:/fs1/tor_project/geo-rag/mcp_client.py ~/mcp_client.py
```

**Step 3: Create .mcp.json**
```bash
# Create config for Claude Code
cat > ~/.config/claude-code/.mcp.json << 'EOF'
{
  "mcpServers": {
    "geo-rag-remote": {
      "command": "python",
      "args": ["/home/user/mcp_client.py"],
      "env": {
        "RAG_SERVER_URL": "http://<SERVER_IP>:8001"
      }
    }
  }
}
EOF
```

**Step 4: Test connection**
```bash
# Run MCP client
python ~/mcp_client.py

# In Claude Code: "Check RAG server status"
```

**Estimated Time**: 15 minutes per client machine

---

## Task 4.3: Create Usage Documentation

**Objective**: Document how to use the RAG system

**Action**: Create `doc/USAGE.md`

**File Location**: `/fs1/tor_project/geo-rag/doc/USAGE.md`

**File Content**: (See separate file - comprehensive usage guide with examples)

**Key Sections**:
- Starting/stopping services
- Indexing new code
- Search examples for geospatial code
- Common queries
- Troubleshooting

**Estimated Time**: 30 minutes

---

## Task 4.4: Create Maintenance Guide

**Objective**: Document ongoing maintenance tasks

**Action**: Create `doc/MAINTENANCE.md`

**File Location**: `/fs1/tor_project/geo-rag/doc/MAINTENANCE.md`

**Key Sections**:
- Reindexing after code updates
- Backup procedures
- Monitoring disk usage
- Updating embeddings model
- Scaling considerations

**Estimated Time**: 20 minutes

---

## Task 4.5: Add Basic Authentication (Optional)

**Objective**: Secure API with basic authentication

**Action**: Update `rag_server.py` with FastAPI security

**Changes Needed**:
```python
# Add to rag_server.py
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from secrets import compare_digest

security = HTTPBasic()

# Add authentication dependency
def verify_credentials(credentials: HTTPBasicCredentials = Depends(security)):
    correct_username = os.getenv("API_USERNAME", "admin")
    correct_password = os.getenv("API_PASSWORD", "changeme")

    if not (compare_digest(credentials.username, correct_username) and
            compare_digest(credentials.password, correct_password)):
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username

# Add to endpoints:
# @app.post("/index", dependencies=[Depends(verify_credentials)])
```

**Update .env**:
```bash
API_USERNAME=your_username
API_PASSWORD=your_secure_password
```

**Estimated Time**: 20 minutes

**Decision**: Implement now or defer to production hardening?

---

## Task 4.6: Create README for Project Root

**Objective**: Quick start guide in project root

**Action**: Create `README.md`

**File Location**: `/fs1/tor_project/geo-rag/README.md`

**Content**: Quick overview with links to detailed docs

**Estimated Time**: 15 minutes

---

# SUCCESS CRITERIA

## Phase 1 Complete ✅
- [ ] All infrastructure files created
- [ ] Docker services start successfully
- [ ] ChromaDB accessible
- [ ] RAG API responds to health checks
- [ ] GPU detected and enabled
- [ ] No errors in logs

## Phase 2 Complete ✅
- [ ] Small test dataset indexed (test_drought)
- [ ] Search returns relevant results
- [ ] MCP client connects to Claude Code
- [ ] Can execute searches via Claude Code
- [ ] All tools working (index, search, list, status)

## Phase 3 Complete ✅
- [ ] Major projects indexed individually
- [ ] (Optional) Full codebase indexed
- [ ] All collections verified and searchable
- [ ] No indexing errors
- [ ] Disk usage within expected range

## Phase 4 Complete ✅
- [ ] Network access configured
- [ ] Client machines can connect
- [ ] Documentation complete (USAGE, MAINTENANCE)
- [ ] README created
- [ ] (Optional) Authentication implemented

---

# ESTIMATED TOTAL TIME

| Phase | Active Work | Passive/Waiting | Total |
|-------|-------------|-----------------|-------|
| Phase 1 | 2.5 hours | 15-20 min | 2.5-3 hours |
| Phase 2 | 1 hour | 10-15 min | 1-1.5 hours |
| Phase 3 | 1 hour | 2-4 hours | 3-5 hours |
| Phase 4 | 1.5 hours | - | 1.5 hours |
| **TOTAL** | **6 hours** | **2.5-4.5 hours** | **8.5-10.5 hours** |

**Note**: Passive time can be used for other work while indexing runs.

---

# NEXT STEPS AFTER COMPLETION

1. **Test with Real Queries**: Use actual geospatial search queries from team
2. **Performance Tuning**: Adjust chunk sizes if results not optimal
3. **Add More Features**:
   - Incremental indexing (only changed files)
   - Web UI for search
   - Monitoring dashboard
4. **Migration to Qdrant** (if ChromaDB performance issues)
5. **Production Hardening**:
   - HTTPS/TLS
   - Better authentication (JWT)
   - Rate limiting
   - Backup automation

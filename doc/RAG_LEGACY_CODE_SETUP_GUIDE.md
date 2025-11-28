# Complete Guide: RAG System for Legacy Code with Claude Code Integration

**Author**: Comprehensive guide based on multiple reference implementations  
**Last Updated**: November 2024  
**Use Case**: Semantic search for legacy codebases (especially geospatial/satellite processing code)

---

## Table of Contents

1. [Overview & Architecture](#overview--architecture)
2. [Prerequisites](#prerequisites)
3. [Setup Option 1: Local RAG (Single Machine)](#setup-option-1-local-rag-single-machine)
4. [Setup Option 2: Remote GPU Server](#setup-option-2-remote-gpu-server)
5. [Configuration for Geospatial Code](#configuration-for-geospatial-code)
6. [Usage with Claude Code](#usage-with-claude-code)
7. [Troubleshooting](#troubleshooting)
8. [Reference Projects](#reference-projects)

---

## Overview & Architecture

### What is RAG for Code?

RAG (Retrieval-Augmented Generation) for code enables semantic search across your codebase. Instead of keyword matching, it understands **meaning** - so searching for "authentication" will find related code using terms like "login", "verify credentials", etc.

### Key Components

```
┌─────────────────────────────────────────────────────────────┐
│                      Claude Code / IDE                       │
└────────────────────────┬────────────────────────────────────┘
                         │ MCP Protocol
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    MCP Server (Bridge)                       │
│  - Handles requests from Claude Code                         │
│  - Formats queries and responses                             │
└────────────────────────┬────────────────────────────────────┘
                         │
            ┌────────────┴────────────┐
            ▼                         ▼
┌─────────────────────┐    ┌─────────────────────┐
│  Embedding Model    │    │   Vector Database   │
│  (Ollama/OpenAI)    │    │  (Qdrant/ChromaDB)  │
│  - Converts text    │    │  - Stores embeddings│
│    to vectors       │    │  - Fast similarity  │
│                     │    │    search           │
└─────────────────────┘    └─────────────────────┘
```

### How It Works

1. **Indexing Phase** (one-time or periodic):
   - Code files are read and split into chunks
   - Each chunk is converted to a vector embedding
   - Embeddings stored in vector database with metadata

2. **Query Phase** (when you ask Claude Code):
   - Your question is converted to a vector
   - Vector DB finds most similar code chunks
   - Relevant code returned to Claude Code
   - Claude Code uses context to answer

---

## Prerequisites

### Hardware Requirements

**Minimum (Local Setup)**:
- CPU: 4 cores
- RAM: 16 GB (8GB for models, 4GB for vector DB, 4GB system)
- Disk: 10 GB free
- OS: Linux, macOS, Windows (with WSL recommended for Windows)

**Recommended (GPU Server)**:
- CPU: 8+ cores
- RAM: 32 GB
- GPU: NVIDIA with 8GB+ VRAM (optional but recommended)
- Disk: 20 GB SSD

### Software Requirements

- **Docker**: For containerized components
- **Python**: 3.8+ (3.10+ recommended)
- **Node.js**: 18+ (if using Node-based MCP servers)
- **Git**: For cloning repositories

---

## Setup Option 1: Local RAG (Single Machine)

This setup runs everything on your local machine - ideal for getting started quickly and maximum privacy.

### Step 1: Install Core Dependencies

#### 1.1 Install Docker

```bash
# Linux (Ubuntu/Debian)
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
# Log out and back in

# macOS
# Download Docker Desktop from docker.com

# Windows
# Download Docker Desktop from docker.com
# Enable WSL 2 backend
```

#### 1.2 Install Ollama (Local LLM & Embeddings)

```bash
# Linux & macOS
curl -fsSL https://ollama.com/install.sh | sh

# Windows (PowerShell)
# Download from ollama.com/download

# Pull required models
ollama pull nomic-embed-text    # Embedding model (274MB)
ollama pull phi3:medium         # Optional: local LLM (7.9GB)
```

#### 1.3 Install Python Dependencies

```bash
# Create project directory
mkdir ~/rag-legacy-code
cd ~/rag-legacy-code

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install core packages
pip install --upgrade pip
pip install fastmcp chromadb langchain langchain-community sentence-transformers
```

### Step 2: Setup Vector Database

**Option A: ChromaDB (Simpler, good for <100K chunks)**

```bash
# Run ChromaDB server
docker run -d --name chromadb \
  -p 8000:8000 \
  -v ~/chroma_data:/chroma/chroma \
  chromadb/chroma:latest

# Verify it's running
curl http://localhost:8000/api/v1/heartbeat
```

**Option B: Qdrant (Better for large codebases)**

```bash
# Run Qdrant server
docker run -d --name qdrant \
  -p 6333:6333 -p 6334:6334 \
  -v ~/qdrant_storage:/qdrant/storage:z \
  qdrant/qdrant:latest

# Verify it's running
curl http://localhost:6333/
```

### Step 3: Create MCP Server for Code Indexing

Create `mcp_code_rag.py`:

```python
#!/usr/bin/env python3
"""
MCP Server for Legacy Code RAG
Supports semantic search across codebase using local embeddings
"""

import os
import logging
from pathlib import Path
from typing import List, Dict, Any
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from mcp.server.fastmcp import FastMCP

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize MCP server
mcp = FastMCP("legacy-code-rag")

# Initialize embedding model (runs locally)
embedding_model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')

# Connect to ChromaDB
chroma_client = chromadb.HttpClient(host='localhost', port=8000)
collection_name = "legacy_codebase"

# Language-specific file extensions
CODE_EXTENSIONS = {
    '.py': 'python',
    '.sh': 'shell',
}


def chunk_code(content: str, file_path: str, chunk_size: int = 1000, overlap: int = 100) -> List[Dict]:
    """
    Split code into semantic chunks with overlap
    
    Args:
        content: File content
        file_path: Path to file
        chunk_size: Maximum characters per chunk
        overlap: Characters to overlap between chunks
        
    Returns:
        List of chunk dictionaries
    """
    lines = content.split('\n')
    chunks = []
    current_chunk = []
    current_size = 0
    chunk_index = 0
    
    for line_num, line in enumerate(lines, 1):
        current_chunk.append(line)
        current_size += len(line) + 1  # +1 for newline
        
        if current_size >= chunk_size:
            chunk_text = '\n'.join(current_chunk)
            chunks.append({
                'text': chunk_text,
                'file_path': file_path,
                'chunk_index': chunk_index,
                'start_line': line_num - len(current_chunk) + 1,
                'end_line': line_num,
                'size': current_size
            })
            
            # Keep overlap
            overlap_lines = int(len(current_chunk) * (overlap / chunk_size))
            current_chunk = current_chunk[-overlap_lines:] if overlap_lines > 0 else []
            current_size = sum(len(line) + 1 for line in current_chunk)
            chunk_index += 1
    
    # Add remaining chunk
    if current_chunk:
        chunk_text = '\n'.join(current_chunk)
        chunks.append({
            'text': chunk_text,
            'file_path': file_path,
            'chunk_index': chunk_index,
            'start_line': len(lines) - len(current_chunk) + 1,
            'end_line': len(lines),
            'size': current_size
        })
    
    return chunks


@mcp.tool()
def index_codebase(directory: str, collection: str = "legacy_codebase") -> str:
    """
    Index a codebase directory for semantic search
    
    Args:
        directory: Path to codebase directory
        collection: Name for the collection (default: legacy_codebase)
        
    Returns:
        Status message with indexing statistics
    """
    try:
        directory_path = Path(directory).expanduser().resolve()
        
        if not directory_path.exists():
            return f"Error: Directory not found: {directory}"
        
        # Get or create collection
        try:
            coll = chroma_client.get_collection(collection)
            logger.info(f"Using existing collection: {collection}")
        except:
            coll = chroma_client.create_collection(
                name=collection,
                metadata={"description": f"Code from {directory}"}
            )
            logger.info(f"Created new collection: {collection}")
        
        # Collect code files
        code_files = []
        for ext in CODE_EXTENSIONS.keys():
            code_files.extend(directory_path.rglob(f'*{ext}'))
        
        total_chunks = 0
        total_files = 0
        
        # Process each file
        for file_path in code_files:
            try:
                # Skip large files (>5MB)
                if file_path.stat().st_size > 5 * 1024 * 1024:
                    logger.warning(f"Skipping large file: {file_path}")
                    continue
                
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                
                # Chunk the file
                chunks = chunk_code(content, str(file_path))
                
                if not chunks:
                    continue
                
                # Generate embeddings
                chunk_texts = [c['text'] for c in chunks]
                embeddings = embedding_model.encode(chunk_texts, show_progress_bar=False)
                
                # Prepare metadata
                ids = [f"{file_path}_{c['chunk_index']}" for c in chunks]
                metadatas = [
                    {
                        'file_path': c['file_path'],
                        'chunk_index': c['chunk_index'],
                        'start_line': c['start_line'],
                        'end_line': c['end_line'],
                        'language': CODE_EXTENSIONS.get(file_path.suffix, 'unknown')
                    }
                    for c in chunks
                ]
                
                # Add to collection
                coll.add(
                    embeddings=embeddings.tolist(),
                    documents=chunk_texts,
                    metadatas=metadatas,
                    ids=ids
                )
                
                total_chunks += len(chunks)
                total_files += 1
                
                if total_files % 10 == 0:
                    logger.info(f"Indexed {total_files} files, {total_chunks} chunks...")
                
            except Exception as e:
                logger.error(f"Error processing {file_path}: {e}")
                continue
        
        return (f"✅ Indexing complete!\n"
                f"Files indexed: {total_files}\n"
                f"Total chunks: {total_chunks}\n"
                f"Collection: {collection}")
                
    except Exception as e:
        logger.error(f"Indexing error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def search_code(query: str, collection: str = "legacy_codebase", top_k: int = 5) -> str:
    """
    Search for relevant code using semantic similarity
    
    Args:
        query: Search query describing what you're looking for
        collection: Collection name to search (default: legacy_codebase)
        top_k: Number of results to return (default: 5)
        
    Returns:
        Formatted search results with code snippets
    """
    try:
        # Get collection
        coll = chroma_client.get_collection(collection)
        
        # Generate query embedding
        query_embedding = embedding_model.encode([query])[0]
        
        # Search
        results = coll.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=top_k
        )
        
        if not results['documents'] or not results['documents'][0]:
            return "No results found."
        
        # Format results
        output = f"🔍 Found {len(results['documents'][0])} relevant code snippets:\n\n"
        
        for i, (doc, metadata, distance) in enumerate(zip(
            results['documents'][0],
            results['metadatas'][0],
            results['distances'][0]
        ), 1):
            output += f"### Result {i}\n"
            output += f"**File**: `{metadata['file_path']}`\n"
            output += f"**Lines**: {metadata['start_line']}-{metadata['end_line']}\n"
            output += f"**Language**: {metadata['language']}\n"
            output += f"**Relevance**: {(1 - distance) * 100:.1f}%\n\n"
            output += f"```{metadata['language']}\n{doc}\n```\n\n"
            output += "---\n\n"
        
        return output
        
    except Exception as e:
        logger.error(f"Search error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def list_collections() -> str:
    """
    List all indexed code collections
    
    Returns:
        List of collection names with metadata
    """
    try:
        collections = chroma_client.list_collections()
        
        if not collections:
            return "No collections found. Use index_codebase to create one."
        
        output = f"📚 Found {len(collections)} collection(s):\n\n"
        
        for coll in collections:
            count = coll.count()
            metadata = coll.metadata or {}
            output += f"- **{coll.name}**\n"
            output += f"  - Chunks: {count}\n"
            output += f"  - Description: {metadata.get('description', 'N/A')}\n\n"
        
        return output
        
    except Exception as e:
        return f"❌ Error: {str(e)}"


@mcp.tool()
def get_file_content(file_path: str, start_line: int = None, end_line: int = None) -> str:
    """
    Get content from a specific file
    
    Args:
        file_path: Path to the file
        start_line: Starting line number (optional)
        end_line: Ending line number (optional)
        
    Returns:
        File content or specific lines
    """
    try:
        path = Path(file_path).expanduser().resolve()
        
        if not path.exists():
            return f"❌ File not found: {file_path}"
        
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            if start_line is not None and end_line is not None:
                lines = f.readlines()
                content = ''.join(lines[start_line-1:end_line])
            else:
                content = f.read()
        
        lang = CODE_EXTENSIONS.get(path.suffix, 'text')
        return f"```{lang}\n{content}\n```"
        
    except Exception as e:
        return f"❌ Error: {str(e)}"


if __name__ == "__main__":
    # Run the MCP server
    logger.info("Starting Legacy Code RAG MCP Server...")
    logger.info(f"ChromaDB: http://localhost:8000")
    logger.info(f"Embedding Model: sentence-transformers/all-MiniLM-L6-v2")
    mcp.run()
```

Make it executable:

```bash
chmod +x mcp_code_rag.py
```

### Step 4: Configure Claude Code

Create or edit `.mcp.json` in your project root:

```json
{
  "mcpServers": {
    "legacy-code-rag": {
      "command": "python",
      "args": [
        "/absolute/path/to/mcp_code_rag.py"
      ],
      "env": {
        "PYTHONPATH": "/absolute/path/to/venv/lib/python3.X/site-packages"
      }
    }
  }
}
```

**Important**: Replace `/absolute/path/to/` with your actual paths.

### Step 5: Index Your Codebase

Start Claude Code and use the indexing tool:

```
Index my codebase at /path/to/legacy/code
```

Or test directly:

```bash
python mcp_code_rag.py
# Then use MCP Inspector or test with CLI
```

### Step 6: Use Semantic Search

In Claude Code:

```
"Find all functions that handle satellite data processing"
"Where is the NDVI calculation implemented?"
"Show me authentication middleware code"
```

---

## Setup Option 2: Remote GPU Server

This setup runs the compute-intensive parts (embeddings, vector search) on a separate GPU server.

### Architecture

```
┌──────────────────┐         ┌─────────────────────────┐
│  Local Machine   │         │     GPU Server          │
│                  │         │                         │
│  Claude Code     │◄───────►│  FastAPI RAG Server     │
│  MCP Client      │  HTTP   │  - Embedding Model      │
│                  │         │  - Vector Database      │
└──────────────────┘         │  - Indexing Pipeline    │
                             └─────────────────────────┘
```

### Step 1: GPU Server Setup

#### 1.1 Install Dependencies on GPU Server

```bash
# SSH into GPU server
ssh user@gpu-server-ip

# Install Docker
curl -fsSL https://get.docker.com | sh

# Install NVIDIA Container Toolkit (if using GPU)
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
  sudo tee /etc/apt/sources.list.d/nvidia-docker.list

sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
sudo systemctl restart docker

# Create project directory
mkdir ~/rag-server
cd ~/rag-server
```

#### 1.2 Create Docker Compose Setup

Create `docker-compose.yml`:

```yaml
version: '3.8'

services:
  # Qdrant Vector Database
  qdrant:
    image: qdrant/qdrant:latest
    container_name: qdrant
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - ./qdrant_storage:/qdrant/storage
    environment:
      - QDRANT__SERVICE__GRPC_PORT=6334
    restart: unless-stopped

  # Ollama for embeddings (with GPU support)
  ollama:
    image: ollama/ollama:latest
    container_name: ollama
    ports:
      - "11434:11434"
    volumes:
      - ./ollama_data:/root/.ollama
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
    restart: unless-stopped

  # RAG API Server
  rag-api:
    build: .
    container_name: rag-api
    ports:
      - "8000:8000"
    environment:
      - QDRANT_HOST=qdrant
      - QDRANT_PORT=6333
      - OLLAMA_HOST=http://ollama:11434
      - EMBEDDING_MODEL=nomic-embed-text
    depends_on:
      - qdrant
      - ollama
    volumes:
      - ./code_repositories:/code_repos
    restart: unless-stopped
```

#### 1.3 Create RAG API Server

Create `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY rag_server.py .

# Expose port
EXPOSE 8000

# Run server
CMD ["uvicorn", "rag_server:app", "--host", "0.0.0.0", "--port", "8000"]
```

Create `requirements.txt`:

```
fastapi==0.109.0
uvicorn[standard]==0.27.0
qdrant-client==1.7.0
sentence-transformers==2.3.1
torch==2.1.2
pydantic==2.5.3
python-multipart==0.0.6
```

Create `rag_server.py`:

```python
"""
RAG API Server for Remote GPU Processing
Runs on GPU server to handle embeddings and vector search
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import List, Optional, Dict
import torch
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
import os
from pathlib import Path
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(title="RAG Code Search API")

# Configuration from environment
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")

# Initialize components
device = 'cuda' if torch.cuda.is_available() else 'cpu'
logger.info(f"Using device: {device}")

embedding_model = SentenceTransformer(
    'sentence-transformers/all-MiniLM-L6-v2',
    device=device
)

qdrant_client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)

# Models
class IndexRequest(BaseModel):
    directory: str
    collection_name: str = "codebase"
    chunk_size: int = 1000
    extensions: List[str] = ['.py', '.js', '.java', '.cpp']

class SearchRequest(BaseModel):
    query: str
    collection_name: str = "codebase"
    top_k: int = 5

class SearchResult(BaseModel):
    content: str
    file_path: str
    score: float
    metadata: Dict


@app.on_event("startup")
async def startup_event():
    logger.info("RAG API Server starting...")
    logger.info(f"Qdrant: {QDRANT_HOST}:{QDRANT_PORT}")
    logger.info(f"Device: {device}")
    logger.info(f"Embedding Model: {embedding_model}")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "device": device,
        "gpu_available": torch.cuda.is_available(),
        "qdrant_connected": qdrant_client.get_collections() is not None
    }


@app.post("/index")
async def index_codebase(
    request: IndexRequest,
    background_tasks: BackgroundTasks
):
    """Index a codebase directory"""
    try:
        # Create collection if not exists
        collections = [c.name for c in qdrant_client.get_collections().collections]
        
        if request.collection_name not in collections:
            qdrant_client.create_collection(
                collection_name=request.collection_name,
                vectors_config=VectorParams(
                    size=384,  # all-MiniLM-L6-v2 dimension
                    distance=Distance.COSINE
                )
            )
        
        # Process files
        code_dir = Path(request.directory)
        if not code_dir.exists():
            raise HTTPException(status_code=400, detail="Directory not found")
        
        points = []
        point_id = 0
        
        for ext in request.extensions:
            for file_path in code_dir.rglob(f'*{ext}'):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    # Chunk file
                    chunks = chunk_file(content, request.chunk_size)
                    
                    # Generate embeddings
                    embeddings = embedding_model.encode(chunks)
                    
                    # Create points
                    for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                        points.append(PointStruct(
                            id=point_id,
                            vector=embedding.tolist(),
                            payload={
                                "content": chunk,
                                "file_path": str(file_path),
                                "chunk_index": i,
                                "extension": ext
                            }
                        ))
                        point_id += 1
                    
                except Exception as e:
                    logger.error(f"Error processing {file_path}: {e}")
                    continue
        
        # Upload to Qdrant
        qdrant_client.upsert(
            collection_name=request.collection_name,
            points=points
        )
        
        return {
            "status": "success",
            "collection": request.collection_name,
            "indexed_points": len(points)
        }
        
    except Exception as e:
        logger.error(f"Indexing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/search")
async def search_code(request: SearchRequest) -> List[SearchResult]:
    """Search for relevant code"""
    try:
        # Generate query embedding
        query_embedding = embedding_model.encode([request.query])[0]
        
        # Search Qdrant
        results = qdrant_client.search(
            collection_name=request.collection_name,
            query_vector=query_embedding.tolist(),
            limit=request.top_k
        )
        
        # Format results
        search_results = [
            SearchResult(
                content=hit.payload["content"],
                file_path=hit.payload["file_path"],
                score=hit.score,
                metadata={
                    "chunk_index": hit.payload["chunk_index"],
                    "extension": hit.payload["extension"]
                }
            )
            for hit in results
        ]
        
        return search_results
        
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def chunk_file(content: str, chunk_size: int = 1000) -> List[str]:
    """Simple line-based chunking"""
    lines = content.split('\n')
    chunks = []
    current_chunk = []
    current_size = 0
    
    for line in lines:
        current_chunk.append(line)
        current_size += len(line)
        
        if current_size >= chunk_size:
            chunks.append('\n'.join(current_chunk))
            current_chunk = []
            current_size = 0
    
    if current_chunk:
        chunks.append('\n'.join(current_chunk))
    
    return chunks


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

#### 1.4 Start Services on GPU Server

```bash
# Start all services
docker-compose up -d

# Check logs
docker-compose logs -f

# Pull Ollama embedding model
docker exec ollama ollama pull nomic-embed-text

# Test health
curl http://localhost:8000/health
```

### Step 2: Local MCP Client Setup

On your local machine, create `mcp_remote_rag.py`:

```python
#!/usr/bin/env python3
"""
MCP Client for Remote RAG Server
Connects Claude Code to remote GPU server
"""

import httpx
import asyncio
from mcp.server.fastmcp import FastMCP
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
RAG_SERVER_URL = "http://YOUR_GPU_SERVER_IP:8000"  # Update this!

mcp = FastMCP("remote-rag")


@mcp.tool()
async def index_remote_codebase(directory: str, collection: str = "codebase") -> str:
    """
    Index a codebase on the remote server
    
    Args:
        directory: Path on the server (must be mounted in Docker)
        collection: Collection name
    """
    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            response = await client.post(
                f"{RAG_SERVER_URL}/index",
                json={
                    "directory": directory,
                    "collection_name": collection
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                return f"✅ Indexed {data['indexed_points']} code chunks into '{collection}'"
            else:
                return f"❌ Error: {response.text}"
                
        except Exception as e:
            return f"❌ Connection error: {str(e)}"


@mcp.tool()
async def search_remote_code(query: str, collection: str = "codebase", top_k: int = 5) -> str:
    """
    Search for code on remote server
    
    Args:
        query: Search query
        collection: Collection name
        top_k: Number of results
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                f"{RAG_SERVER_URL}/search",
                json={
                    "query": query,
                    "collection_name": collection,
                    "top_k": top_k
                }
            )
            
            if response.status_code == 200:
                results = response.json()
                
                output = f"🔍 Found {len(results)} results:\n\n"
                
                for i, result in enumerate(results, 1):
                    output += f"### Result {i}\n"
                    output += f"**File**: `{result['file_path']}`\n"
                    output += f"**Score**: {result['score']:.3f}\n\n"
                    output += f"```\n{result['content']}\n```\n\n"
                    output += "---\n\n"
                
                return output
            else:
                return f"❌ Error: {response.text}"
                
        except Exception as e:
            return f"❌ Connection error: {str(e)}"


if __name__ == "__main__":
    logger.info(f"Connecting to RAG server at {RAG_SERVER_URL}")
    mcp.run()
```

Configure in `.mcp.json`:

```json
{
  "mcpServers": {
    "remote-rag": {
      "command": "python",
      "args": ["/path/to/mcp_remote_rag.py"]
    }
  }
}
```

---

## Configuration for Geospatial Code

### Optimizations for GEE/Satellite Processing Code

Add geospatial-specific handling to your indexer:

```python
# Add to mcp_code_rag.py or rag_server.py

# Geospatial-specific patterns
GEO_PATTERNS = {
    'vegetation_indices': ['NDVI', 'EVI', 'SAVI', 'NDWI', 'GNDVI'],
    'sensors': ['Sentinel-1', 'Sentinel-2', 'Landsat-8', 'Landsat-9', 'MODIS'],
    'ml_models': ['CNN', 'LSTM', 'RandomForest', 'XGBoost', 'SVM'],
    'processing': ['mosaic', 'composite', 'reducer', 'ee.Reducer'],
    'temporal': ['time series', 'temporal', 'dateRange', 'filterDate']
}

def extract_geo_metadata(content: str, file_path: str) -> dict:
    """Extract geospatial-specific metadata"""
    metadata = {
        'is_gee': 'ee.' in content or 'Earth Engine' in content,
        'sensors': [],
        'indices': [],
        'ml_components': [],
        'has_temporal': False
    }
    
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

# Use in chunking:
# metadatas.append({
#     **base_metadata,
#     **extract_geo_metadata(chunk_text, file_path)
# })
```

### Custom Search Queries for Geospatial Work

```python
@mcp.tool()
def search_geo_pattern(pattern_type: str, collection: str = "legacy_codebase") -> str:
    """
    Search for specific geospatial patterns
    
    Args:
        pattern_type: One of 'sensors', 'indices', 'ml', 'temporal'
        collection: Collection name
    """
    queries = {
        'sensors': "multi-sensor data fusion satellite imagery processing",
        'indices': "vegetation index NDVI EVI calculation",
        'ml': "machine learning model CNN LSTM prediction",
        'temporal': "time series temporal analysis date filtering"
    }
    
    query = queries.get(pattern_type, pattern_type)
    return search_code(query, collection)
```

---

## Usage with Claude Code

### Example Workflows

**1. Initial Setup**

```
# Start Claude Code
claude-code

# In Claude Code:
"Please index my legacy GEE codebase at /home/user/projects/satellite-processing"
```

**2. Finding Specific Functionality**

```
"Where in the codebase do we calculate NDVI from Sentinel-2 data?"

"Show me all functions that handle time series prediction using LSTM"

"Find the code that merges Sentinel-1 and Sentinel-2 data"
```

**3. Understanding Workflows**

```
"Explain how the sugarcane yield prediction pipeline works"

"What's the difference between our NDVI and EVI implementations?"

"Show me all places where we use Google Earth Engine reducers"
```

**4. Refactoring Support**

```
"Find all files that import the old authentication module"

"List all functions that use deprecated GEE API calls"
```

### Tips for Better Results

1. **Be Specific**: "Sentinel-2 NDVI calculation" better than "vegetation index"
2. **Use Domain Terms**: Use actual variable/function names from your code
3. **Combine Concepts**: "CNN LSTM sugarcane yield" finds multi-modal approaches
4. **Ask for Context**: "Show me how X is used in the codebase"

---

## Troubleshooting

### Common Issues

#### Issue: "Collection not found"

**Solution**:
```bash
# List collections
curl http://localhost:8000/api/v1/collections  # ChromaDB
curl http://localhost:6333/collections  # Qdrant

# Re-index if needed
```

#### Issue: "Embedding model taking too long"

**Solution**:
- Reduce chunk size: `chunk_size=500`
- Process fewer files at once
- Use smaller embedding model: `all-MiniLM-L6-v2` (384 dim) instead of larger models

#### Issue: "Out of memory during indexing"

**Solution**:
```python
# Add batch processing
BATCH_SIZE = 10
for i in range(0, len(files), BATCH_SIZE):
    batch = files[i:i+BATCH_SIZE]
    process_batch(batch)
```

#### Issue: "Claude Code can't find MCP server"

**Solution**:
1. Check absolute paths in `.mcp.json`
2. Verify Python virtual environment path
3. Test server directly: `python mcp_code_rag.py`
4. Check Claude Code logs: `Help → Show Logs`

#### Issue: "Poor search results"

**Solution**:
- Adjust chunk size (try 800-1500 characters)
- Increase overlap: `overlap=150`
- Use hybrid search (semantic + keyword)
- Add more domain-specific metadata

### Debugging

**Test MCP server directly**:

```bash
# Install MCP inspector
npm install -g @modelcontextprotocol/inspector

# Run inspector
npx @modelcontextprotocol/inspector python mcp_code_rag.py

# Open browser to test tools
```

**Check vector database**:

```python
# ChromaDB
import chromadb
client = chromadb.HttpClient(host='localhost', port=8000)
print(client.list_collections())
coll = client.get_collection("legacy_codebase")
print(f"Total chunks: {coll.count()}")

# Qdrant
from qdrant_client import QdrantClient
client = QdrantClient(host="localhost", port=6333)
print(client.get_collections())
```

---

## Reference Projects

These implementations provided the foundation for this guide:

1. **rag-code-mcp** (doITmagic)
   - Full-featured Go implementation
   - Multi-language AST analysis
   - GitHub: https://github.com/doITmagic/rag-code-mcp

2. **agenticRAG-MCP** (aibozo)
   - Self-critiquing retrieval loop
   - LangGraph orchestration
   - GitHub: https://github.com/aibozo/agenticRAG-MCP

3. **mcp-rag** (seanshin0214)
   - Simple, document-focused
   - Good for getting started
   - GitHub: https://github.com/seanshin0214/mcp-rag

4. **Anthropic Cookbook**
   - Official examples and patterns
   - GitHub: https://github.com/anthropics/anthropic-cookbook

### Additional Resources

- **Model Context Protocol Docs**: https://modelcontextprotocol.io
- **Ollama**: https://ollama.com
- **Qdrant**: https://qdrant.tech
- **ChromaDB**: https://www.trychroma.com
- **LangChain**: https://langchain.com

---

## Next Steps

1. **Start Simple**: Use local setup to understand the workflow
2. **Optimize Chunks**: Experiment with chunk sizes for your code style
3. **Add Metadata**: Include project-specific tags and categories
4. **Scale Up**: Move to GPU server when needed
5. **Integrate CI/CD**: Auto-reindex on code commits
6. **Add Features**:
   - Incremental indexing (only changed files)
   - Multiple embedding models
   - Cross-repository search
   - Code similarity detection

---

## License

This guide synthesizes information from multiple open-source projects, each with their own licenses (typically MIT). Please refer to individual project repositories for specific licensing terms.

---

**Questions or Issues?**

- Review the troubleshooting section
- Check reference project issues
- Test with MCP Inspector
- Verify all services are running (Docker, Ollama, Vector DB)

**Happy Coding! 🚀**

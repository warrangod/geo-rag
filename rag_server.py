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

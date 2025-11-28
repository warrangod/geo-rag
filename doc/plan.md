Implementation Plan: RAG System for Legacy Geospatial Code

 Project Overview

 Build a RAG (Retrieval-Augmented Generation) system to enable semantic search across ~27,835 Python files from /fs1/tor_project/. This will allow natural
 language queries like "Where is NDVI calculated from Sentinel-2 data?" via Claude Code.

 Selected Approach

 Deployment: Remote GPU server setup (this machine has GPU, accessible by other machines)
 Vector DB: ChromaDB (simpler setup for quick start)
 Priority: Minimal viable product - get basic functionality working, then optimize
 Starting Scope: Test with small subset first, then scale to full codebase

 Architecture

 ┌─────────────────────┐         ┌──────────────────────────────┐
 │  Client Machines    │         │   This GPU Server            │
 │  - Claude Code      │◄───────►│   - Docker Compose           │
 │  - MCP Client       │  HTTP   │   - ChromaDB                 │
 │                     │         │   - RAG API Server           │
 └─────────────────────┘         │   - Embedding Model (GPU)    │
                                 └──────────────────────────────┘

 Implementation Steps

 Phase 1: Core Infrastructure Setup

 1.1 Create Project Structure

 /fs1/tor_project/geo-rag/
 ├── docker-compose.yml       # Docker services config
 ├── Dockerfile               # RAG API server image
 ├── requirements.txt         # Python dependencies
 ├── rag_server.py           # FastAPI server for embeddings/search
 ├── mcp_client.py           # MCP client for Claude Code
 ├── .env.example            # Environment variables template
 ├── .mcp.json.example       # MCP config template
 └── doc/                    # Existing documentation

 1.2 Create Docker Compose Configuration

 Services to deploy:
 - ChromaDB: Vector database (port 8000)
 - RAG API Server: FastAPI app with GPU-accelerated embeddings (port 8001)

 Key configuration:
 - Mount /fs1/tor_project/ into containers for code access
 - Enable GPU passthrough for embedding model
 - Persistent volumes for ChromaDB data

 1.3 Implement RAG API Server (rag_server.py)

 FastAPI application with endpoints:
 - POST /index - Index Python files from specified directory
 - POST /search - Semantic search with query string
 - GET /health - Health check and GPU status
 - GET /collections - List indexed collections

 Features:
 - GPU-accelerated embeddings using SentenceTransformers
 - Batch processing (10 files at a time for quick start)
 - Skip files >5MB
 - Chunk code: 1000 chars, 100 char overlap
 - Geospatial metadata extraction (NDVI, Sentinel-2, CNN, etc.)

 1.4 Implement MCP Client (mcp_client.py)

 MCP server for Claude Code with tools:
 - index_codebase(directory, collection) - Trigger indexing via API
 - search_code(query, collection, top_k) - Search via API
 - list_collections() - List collections via API

 Uses httpx to communicate with RAG API server.

 Phase 2: Testing & Initial Indexing

 2.1 Start Services

 cd /fs1/tor_project/geo-rag
 docker-compose up -d
 docker-compose logs -f  # Monitor startup

 2.2 Test with Small Subset

 Index one small project first:
 # Example: doae_drought_project (~12 Python files)
 curl -X POST http://localhost:8001/index \
   -H "Content-Type: application/json" \
   -d '{"directory": "/code/doae_drought_project", "collection": "test_collection"}'

 2.3 Configure Claude Code

 Create .mcp.json in user's Claude Code config:
 {
   "mcpServers": {
     "geo-rag": {
       "command": "python",
       "args": ["/fs1/tor_project/geo-rag/mcp_client.py"]
     }
   }
 }

 2.4 Test Search Functionality

 In Claude Code:
 "Search for NDVI calculations in the test collection"
 "Find CNN model implementations"

 Phase 3: Full Codebase Indexing

 3.1 Index All Python Files

 Once testing succeeds, index full /fs1/tor_project/:
 - Expected: ~27,835 files → ~150,000-200,000 chunks
 - Processing time: ~2-4 hours with GPU
 - ChromaDB size: ~5-10 GB

 Strategy:
 - Process by project subdirectory
 - Create separate collections for major projects (optional)
 - Monitor memory usage

 3.2 Create Collection Strategy

 Option A: Single collection
 - Collection name: tor_legacy_codebase
 - All 27K+ files in one searchable index

 Option B: Multiple collections (recommended for quick start)
 - doae_drought - Drought prediction project
 - sugarcane_burn - Burn scars detection
 - sugarcane_classify - Sugarcane classification
 - forest_type - Forest type modeling
 - full_codebase - Everything (create last)

 Phase 4: Network Access Configuration

 4.1 Expose API Server to Network

 Update docker-compose.yml:
 - Bind API to 0.0.0.0:8001 (already planned)
 - Optional: Add nginx reverse proxy for HTTPS
 - Optional: Add authentication (BasicAuth or API key)

 4.2 Client Machine Setup

 On other machines wanting to use the RAG system:
 1. Install Python 3.8+
 2. Copy mcp_client.py
 3. Update RAG_SERVER_URL to http://<gpu-server-ip>:8001
 4. Configure .mcp.json in Claude Code

 Phase 5: Documentation & Monitoring

 5.1 Create Usage Guide

 Document in doc/USAGE.md:
 - How to start/stop services
 - How to index new code
 - Example search queries for geospatial code
 - Troubleshooting common issues

 5.2 Add Monitoring

 Simple monitoring via API:
 - /health endpoint shows GPU status, ChromaDB connection
 - Docker logs for debugging
 - Optional: Add Prometheus metrics later

 Implementation Details

 File Processing Strategy

 Chunking:
 - Size: 1000 characters (balance between context and precision)
 - Overlap: 100 characters (preserve context at boundaries)
 - Method: Line-based splitting (preserves code structure)

 Metadata per chunk:
 {
   "file_path": "/fs1/tor_project/...",
   "chunk_index": 0,
   "start_line": 1,
   "end_line": 45,
   "language": "python",
   "is_gee": true,  # Contains Earth Engine code
   "sensors": ["Sentinel-2"],  # Detected sensors
   "indices": ["NDVI", "EVI"],  # Vegetation indices
   "has_ml": true  # Contains ML models
 }

 Geospatial Domain Detection:
 GEO_PATTERNS = {
     'vegetation_indices': ['NDVI', 'EVI', 'SAVI', 'NDWI', 'GNDVI'],
     'sensors': ['Sentinel-1', 'Sentinel-2', 'Landsat-8', 'Landsat-9', 'MODIS'],
     'ml_models': ['CNN', 'LSTM', 'RandomForest', 'XGBoost', 'SVM'],
     'gee_markers': ['ee.', 'Earth Engine', 'ee.ImageCollection']
 }

 Embedding Model

 Model: sentence-transformers/all-MiniLM-L6-v2
 - Dimension: 384
 - Size: ~90 MB
 - Speed: Fast on GPU (~1000 chunks/sec)
 - Quality: Good for code semantic search

 Alternatives (for future optimization):
 - nomic-embed-text via Ollama (if Ollama preferred)
 - text-embedding-ada-002 via OpenAI API (better quality, costs money)

 ChromaDB Configuration

 Collection Settings:
 - Distance metric: Cosine similarity
 - No embedding function (we provide embeddings)
 - Persistence: SQLite backend with disk storage

 Expected Storage:
 - 27,835 files → ~150,000 chunks
 - 384 dimensions × 4 bytes × 150K = ~230 MB vectors
 - Plus metadata and original text: ~5-10 GB total

 Quick Start Commands

 # 1. Create project structure
 cd /fs1/tor_project/geo-rag
 mkdir -p data/chroma_data

 # 2. Create all files (Dockerfile, docker-compose.yml, etc.)
 # [Files will be created in implementation phase]

 # 3. Start services
 docker-compose up -d

 # 4. Wait for services to be ready (~30 seconds)
 sleep 30

 # 5. Check health
 curl http://localhost:8001/health

 # 6. Test with small dataset
 curl -X POST http://localhost:8001/index \
   -H "Content-Type: application/json" \
   -d '{
     "directory": "/code/doae_drought_project",
     "collection": "test"
   }'

 # 7. Test search
 curl -X POST http://localhost:8001/search \
   -H "Content-Type: application/json" \
   -d '{
     "query": "NDVI calculation",
     "collection": "test",
     "top_k": 3
   }'

 # 8. Configure Claude Code with MCP client
 # [Copy .mcp.json to Claude Code config directory]

 # 9. Index full codebase (after testing)
 curl -X POST http://localhost:8001/index \
   -H "Content-Type: application/json" \
   -d '{
     "directory": "/code",
     "collection": "tor_codebase"
   }'

 Files to Create

 1. docker-compose.yml - Multi-service Docker setup
 2. Dockerfile - RAG API server image
 3. requirements.txt - Python dependencies
 4. rag_server.py - FastAPI server (~400 lines)
 5. mcp_client.py - MCP client for Claude Code (~150 lines)
 6. .env.example - Environment variables template
 7. .mcp.json.example - MCP config example
 8. .gitignore - Ignore data, env files
 9. README.md - Project setup and usage (quick reference)

 Success Criteria

 Phase 1 Complete:
 - Docker services start successfully
 - ChromaDB accessible at port 8000
 - RAG API responds to health checks
 - GPU detected and working

 Phase 2 Complete:
 - Can index small test directory (~12 files)
 - Can search and get relevant results
 - MCP client connects to Claude Code
 - Claude Code can trigger search via natural language

 Phase 3 Complete:
 - Full codebase indexed (~27K files)
 - Search returns relevant geospatial code
 - Multiple collections available

 Phase 4 Complete:
 - Other machines can access the API
 - Documentation complete
 - Basic monitoring in place

 Estimated Timeline

 - Phase 1: 1-2 hours (create files, test Docker setup)
 - Phase 2: 30-60 minutes (test with small dataset)
 - Phase 3: 2-4 hours (full indexing, mostly waiting)
 - Phase 4: 30 minutes (network setup, docs)

 Total: ~4-6 hours of active work + 2-4 hours indexing time

 Risks & Mitigations

 Risk: Out of memory during indexing
 - Mitigation: Batch size of 10 files, skip files >5MB, monitor with docker stats

 Risk: ChromaDB performance degrades with 150K+ chunks
 - Mitigation: Start with this; if issues arise, migrate to Qdrant later (data can be re-indexed)

 Risk: Slow indexing on GPU
 - Mitigation: Verify GPU access with nvidia-smi in container, ensure CUDA drivers installed

 Risk: Search results not relevant
 - Mitigation: Tune chunk size (try 800-1500), add more metadata, increase top_k results

 Future Enhancements (Post Quick Start)

 1. Incremental indexing - Only reindex changed files
 2. Better authentication - JWT tokens or API keys
 3. Web UI - Simple search interface (optional)
 4. Monitoring dashboard - Track usage, performance
 5. Qdrant migration - If ChromaDB becomes bottleneck
 6. Multi-model search - Hybrid semantic + keyword search
 7. Code-specific embeddings - Fine-tuned model for code
 8. CI/CD integration - Auto-reindex on git commits

 Notes

 - This plan prioritizes "working quickly" over "perfect architecture"
 - All code will follow PEP 8 and project guidelines in CLAUDE.md
 - Focus on Python-only for now (can extend to other languages later)
 - Start with minimal error handling, add robustness in iteration
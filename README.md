# GeoRAG - Semantic Code Search for Geospatial Projects

> RAG (Retrieval-Augmented Generation) system for legacy codebases with specialized optimizations for geospatial and satellite processing code using Google Earth Engine (GEE).

**Enable semantic search across your codebase through MCP (Model Context Protocol) integration with Claude Code.**

Instead of keyword searches, ask natural language questions like:
- *"Where is NDVI calculated from Sentinel-2 data?"*
- *"Show me all CNN-LSTM model implementations"*
- *"Find code that merges SAR and optical data"*

---

## 🎯 Features

- **Semantic Code Search**: Vector-based similarity search using embeddings
- **MCP Integration**: Works seamlessly with Claude Code via Model Context Protocol
- **AST-Based Chunking**: Intelligent code splitting that preserves syntax and context
- **Geospatial Optimizations**: Specialized metadata extraction for:
  - Vegetation indices (NDVI, EVI, SAVI, NDWI, GNDVI)
  - Satellite sensors (Sentinel-1/2, Landsat-8/9, MODIS)
  - ML models (CNN, LSTM, RandomForest, XGBoost)
  - GEE-specific patterns (reducers, composites, temporal processing)
- **Domain Collections**: Organize code by project domains for faster, more relevant searches
- **Docker Deployment**: Easy setup with Docker Compose (GPU support optional)

---

## 📊 Current Status

**Production Collections (5 domains, 219 files, 5,730 code chunks)**:

| Collection | Files | Chunks | Projects |
|------------|-------|--------|----------|
| drought | 77 | 1,300 | doae_drought_project, drought_disaster, model_drought_v2/v3 |
| burnscars | 18 | 1,851 | burnscars_models, hotspot_burn_areas |
| sugarcane | 18 | 145 | sugarcane_classification, sugarcane_burn_scars |
| foresttype | 81 | 2,029 | model_foresttype, model_foresttype_v2 |
| carbon_credit | 25 | 405 | model_carbon_credit_rf_v1, model_carbon_credit_sagemaker |

---

## 🚀 Quick Start (5 minutes)

### Prerequisites
- Docker & Docker Compose
- Python 3.9+
- Claude Code CLI

### 1. Start RAG Server

```bash
# Clone and navigate to project
cd /fs1/tor_project/geo-rag

# Start ChromaDB and RAG API server
docker-compose up -d

# Verify server health
curl http://localhost:8001/health
```

### 2. Setup MCP Client for Claude Code

```bash
# Install MCP dependencies
python3 -m venv venv_mcp
source venv_mcp/bin/activate
pip install fastmcp httpx

# Copy MCP configuration template
cp .mcp.json.example ~/.config/claude-code/.mcp.json

# Edit configuration with your absolute paths
# See doc/MCP_CLAUDE_CODE_SETUP.md for details
```

### 3. Use in Claude Code

```bash
# In Claude Code, use the MCP tools:
mcp__geo-rag__list_collections()
mcp__geo-rag__search_code("NDVI calculation from Sentinel-2")
mcp__geo-rag__check_server_status()
```

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Claude Code (Client)                    │
└────────────────────────┬────────────────────────────────────┘
                         │ MCP Protocol (stdio)
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              MCP Client Bridge (mcp_client.py)               │
│  Tools: index_codebase, search_code, list_collections       │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTP REST API
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              RAG API Server (rag_server.py)                  │
│  - AST-based code chunking                                   │
│  - Geospatial metadata extraction                            │
│  - Embedding generation (sentence-transformers)              │
└───────────┬─────────────────────────┬───────────────────────┘
            │                         │
            ▼                         ▼
┌───────────────────────┐   ┌─────────────────────────────────┐
│   Vector Database     │   │   Embedding Model               │
│   (ChromaDB/Qdrant)   │   │   (all-MiniLM-L6-v2)           │
│   - HNSW indexing     │   │   - GPU/CPU support             │
│   - Persistence       │   │   - 384-dim vectors             │
└───────────────────────┘   └─────────────────────────────────┘
```

**Components**:
- **MCP Client**: Python bridge implementing MCP protocol for Claude Code
- **RAG API Server**: FastAPI server handling indexing and search
- **ChromaDB**: Vector database for storing code embeddings
- **Sentence Transformers**: Embedding model for code vectorization

---

## 📚 Documentation

### Core Documentation
- **[Setup Guide](doc/RAG_LEGACY_CODE_SETUP_GUIDE.md)** - Complete implementation guide with code samples
- **[Quick Reference](doc/RAG_QUICK_REFERENCE.md)** - 5-minute cheat sheet
- **[MCP Setup](doc/MCP_CLAUDE_CODE_SETUP.md)** - Claude Code integration guide
- **[Usage Guide](doc/USAGE.md)** - Daily operations and search queries
- **[Maintenance Guide](doc/MAINTENANCE.md)** - Reindexing, backups, monitoring

### Implementation Details
- **[Implementation Tasks](task-breakdown/IMPLEMENTATION_TASKS.md)** - Phase-by-phase task breakdown
- **[Task Tracker](task-breakdown/TASK_TRACKER.md)** - Real-time progress tracking
- **[AST Chunking Strategy](doc/dev-features/AST-Based_Code_Chunking_Strategy.md)** - Code splitting implementation

### Configuration
- **[Config Instructions](doc/CONFIG_INSTRUCTIONS.md)** - Environment and MCP setup
- **[.env.example](.env.example)** - Environment variables template
- **[.mcp.json.example](.mcp.json.example)** - MCP configuration template

---

## 🔍 Example Search Queries

### Geospatial Domain
```python
# Find NDVI calculations
search_code("NDVI calculation from Sentinel-2")

# Locate machine learning models
search_code("CNN LSTM model for time series prediction")

# Find SAR processing code
search_code("merge SAR and optical data")

# Earth Engine reducers
search_code("Earth Engine reducer for temporal aggregation")
```

### Results Format
```
📄 doae_drought_project/zonal_ndvi_generator.py:45-78
   Relevance: 8.7%

   Class: ZonalNdviGenerator > FunctionDef: calculate_ndvi

   def calculate_ndvi(self, image):
       """Calculate NDVI from Sentinel-2 bands."""
       nir = image.select('B8')
       red = image.select('B4')
       ndvi = nir.subtract(red).divide(nir.add(red))
       return image.addBands(ndvi.rename('NDVI'))

   Metadata: sensor=Sentinel-2, index=NDVI, node_type=FunctionDef
```

---

## 🛠️ Common Operations

### Index New Codebase
```bash
# Via MCP tool in Claude Code
mcp__geo-rag__index_codebase(
    directory="/path/to/project",
    collection="my_project"
)

# Or via API
curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": "/code/my_project",
    "collection": "my_project"
  }'
```

### Search Code
```bash
# Via MCP tool
mcp__geo-rag__search_code(
    query="machine learning model training",
    collection="drought",
    top_k=5
)

# Or via API
curl -X POST http://localhost:8001/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "machine learning model training",
    "collection": "drought",
    "top_k": 5
  }'
```

### List All Collections
```bash
# Via MCP tool
mcp__geo-rag__list_collections()

# Or via API
curl http://localhost:8001/collections
```

### Check Server Status
```bash
# Via MCP tool
mcp__geo-rag__check_server_status()

# Or via API
curl http://localhost:8001/health
```

---

## 🔧 Configuration

### Environment Variables (.env)
```bash
# Vector Database
VECTOR_DB_TYPE=chromadb                    # chromadb or qdrant
CHROMA_HOST=chromadb
CHROMA_PORT=8000
CHROMA_DATA_DIR=/data/chroma_data

# Embedding Model
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
DEVICE=cuda                                # cuda or cpu

# Code Chunking
CHUNK_SIZE=1000                            # Characters per chunk
CHUNK_OVERLAP=100                          # Overlap between chunks

# API Server
API_HOST=0.0.0.0
API_PORT=8001

# Code Directories (mounted in Docker)
CODE_BASE_DIR=/code
```

### Docker Services

**ChromaDB** (Port 8000):
- Vector database for embeddings
- Persistent storage in `data/chroma_data/`
- HTTP API for collection management

**RAG API Server** (Port 8001):
- FastAPI REST endpoints
- Embedding generation
- Code chunking and indexing
- Search functionality

---

## 📦 Dependencies

### Core Libraries
- **FastAPI** - API server framework
- **ChromaDB** - Vector database
- **Sentence Transformers** - Embedding generation
- **FastMCP** - MCP protocol implementation
- **httpx** - HTTP client for MCP

### Code Analysis
- **ast** (stdlib) - Python AST parsing
- **tree-sitter** - Multi-language parsing (optional)

---

## 🚨 Troubleshooting

### Server Won't Start
```bash
# Check Docker containers
docker-compose ps

# View logs
docker-compose logs rag_api
docker-compose logs chromadb

# Restart services
docker-compose restart
```

### MCP Tools Not Available in Claude Code
```bash
# Verify MCP client runs
source venv_mcp/bin/activate
python mcp_client.py

# Check .mcp.json paths are absolute
cat ~/.config/claude-code/.mcp.json

# Restart Claude Code
```

### Poor Search Results
```bash
# Increase number of results
top_k=10  # Default is 5

# Try different queries
# - More specific: "calculate NDVI from Sentinel-2 B4 and B8 bands"
# - More general: "vegetation index calculation"

# Re-index with updated code
# Changes to code require re-indexing the collection
```

---

## 📈 Performance Metrics

**Indexing Performance** (CPU mode):
- Small project (10-20 files): ~10 seconds
- Medium project (50-100 files): ~1-3 minutes
- Large domain (200+ files): ~10-15 minutes

**Search Performance**:
- Query latency: 50-200ms (5-10 results)
- Embedding generation: ~10ms per query
- Vector search: ~40-100ms

**Storage**:
- Average chunk size: ~500-1000 characters
- Embeddings: 384 dimensions per chunk
- Database size: ~100KB per 1000 chunks

---

## 🤝 Contributing

This is an internal project for geospatial code organization. For questions or improvements:

1. Check existing documentation in `doc/`
2. Review task tracker: `task-breakdown/TASK_TRACKER.md`
3. Follow code style guidelines in `CLAUDE.md`

---

## 📝 Development Guidelines

See [CLAUDE.md](CLAUDE.md) for:
- Code style (PEP 8)
- Development philosophy
- Project structure
- Configuration requirements

---

## 🔐 Security

### Local Deployment (Default)
- All processing on local machine
- No API keys needed (after initial model download)
- Works completely offline
- No authentication required for localhost

### Remote Deployment
- Use SSH tunnels for communication
- Add authentication to FastAPI endpoints (Task 4.5)
- Never commit `.env` files or API keys
- Configure firewall rules for port 8001

---

## 📅 Project Timeline

| Phase | Status | Duration | Tasks |
|-------|--------|----------|-------|
| Phase 1: Infrastructure | ✅ Complete | ~30 min | 10/10 |
| Phase 2: Testing & MCP | ✅ Complete | ~1h 7min | 7/7 |
| Phase 3: Full Indexing | ✅ Complete | ~20 min | 4/4 |
| Phase 4: Network & Docs | 🔄 In Progress | ~1.5h | 0/6 |

**Total Progress**: 78% (21/27 tasks)

---

## 🎓 Learn More

### RAG & Vector Search
- [ChromaDB Documentation](https://docs.trychroma.com/)
- [Sentence Transformers](https://www.sbert.net/)
- [Vector Search Explained](https://www.pinecone.io/learn/vector-search/)

### MCP (Model Context Protocol)
- [Anthropic MCP Specification](https://modelcontextprotocol.io/)
- [Claude Code Documentation](https://docs.anthropic.com/claude-code)
- [FastMCP Python Library](https://github.com/jlowin/fastmcp)

### Geospatial & Earth Engine
- [Google Earth Engine](https://earthengine.google.com/)
- [Sentinel-2 Bands](https://sentinel.esa.int/web/sentinel/user-guides/sentinel-2-msi/resolutions/radiometric)
- [NDVI Calculation](https://en.wikipedia.org/wiki/Normalized_difference_vegetation_index)

---

## 📄 License

Internal project for TOR team use.

---

## 🙏 Acknowledgments

This implementation synthesizes patterns from:
- **doITmagic/rag-code-mcp** - Go implementation with multi-language AST
- **aibozo/agenticRAG-MCP** - Self-critiquing retrieval loop
- **seanshin0214/mcp-rag** - Simple document-focused implementation
- **Anthropic Cookbook** - Official MCP patterns

---

**Last Updated**: 2025-11-30 | **Version**: 1.0 | **Maintained By**: TOR Team

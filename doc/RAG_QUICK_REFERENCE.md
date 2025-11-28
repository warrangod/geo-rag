# RAG for Legacy Code - Quick Reference Cheat Sheet

## 🚀 Quick Start (5 Minutes)

### Option 1: Using Pre-built Solution (Recommended for beginners)

```bash
# Install rag-code-mcp (complete solution)
curl -fsSL https://github.com/doITmagic/rag-code-mcp/releases/latest/download/rag-code-mcp_linux_amd64.tar.gz | tar xz
./ragcode-installer -ollama=docker -qdrant=docker

# That's it! It auto-configures Claude Code
```

### Option 2: Manual Setup (Full control)

```bash
# 1. Install Ollama
curl -fsSL https://ollama.com/install.sh | sh
ollama pull nomic-embed-text

# 2. Start ChromaDB
docker run -d -p 8000:8000 -v ~/chroma_data:/chroma/chroma chromadb/chroma

# 3. Install Python dependencies
pip install fastmcp chromadb sentence-transformers

# 4. Download MCP server script (from guide)
# Configure .mcp.json

# 5. Start using in Claude Code
```

---

## 📝 Essential Commands

### ChromaDB

```bash
# Start server
docker run -d --name chromadb -p 8000:8000 -v ~/chroma_data:/chroma/chroma chromadb/chroma

# Stop server
docker stop chromadb

# Check health
curl http://localhost:8000/api/v1/heartbeat

# View collections
curl http://localhost:8000/api/v1/collections
```

### Qdrant

```bash
# Start server
docker run -d --name qdrant -p 6333:6333 -v ~/qdrant_storage:/qdrant/storage qdrant/qdrant

# Check health
curl http://localhost:6333/

# View collections
curl http://localhost:6333/collections
```

### Ollama

```bash
# Pull embedding model
ollama pull nomic-embed-text

# Pull LLM (optional)
ollama pull phi3:medium

# List models
ollama list

# Test embedding
curl http://localhost:11434/api/embeddings -d '{"model": "nomic-embed-text", "prompt": "test"}'
```

---

## ⚙️ Configuration Files

### `.mcp.json` (Claude Code)

**Local Setup:**
```json
{
  "mcpServers": {
    "code-rag": {
      "command": "python",
      "args": ["/absolute/path/to/mcp_code_rag.py"]
    }
  }
}
```

**Remote GPU Server:**
```json
{
  "mcpServers": {
    "remote-rag": {
      "command": "python",
      "args": ["/path/to/mcp_remote_rag.py"],
      "env": {
        "RAG_SERVER_URL": "http://gpu-server-ip:8000"
      }
    }
  }
}
```

### `docker-compose.yml` (GPU Server)

```yaml
version: '3.8'
services:
  qdrant:
    image: qdrant/qdrant:latest
    ports: ["6333:6333"]
    volumes: ["./qdrant_storage:/qdrant/storage"]
  
  ollama:
    image: ollama/ollama:latest
    ports: ["11434:11434"]
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
  
  rag-api:
    build: .
    ports: ["8000:8000"]
    environment:
      - QDRANT_HOST=qdrant
      - OLLAMA_HOST=http://ollama:11434
    depends_on: [qdrant, ollama]
```

---

## 🔍 Common Search Queries (for Geospatial Code)

```python
# In Claude Code or directly to MCP server

# Finding specific functionality
"Where do we calculate NDVI from Sentinel-2?"
"Show me all CNN-LSTM model implementations"
"Find code that merges SAR and optical data"

# Understanding workflows
"Explain the sugarcane yield prediction pipeline"
"How does temporal aggregation work in our code?"

# Refactoring
"Find all uses of deprecated ee.Algorithms"
"List files importing the old auth module"

# Pattern discovery
"Show all vegetation index calculations"
"Find time series processing functions"
```

---

## 🛠️ Troubleshooting Quick Fixes

### MCP Server Not Found

```bash
# Check absolute paths
which python  # Use this path in .mcp.json
pwd           # Get current directory

# Test server directly
python /path/to/mcp_code_rag.py

# Check Claude Code logs
# Help → Show Logs
```

### Out of Memory

```python
# In your indexer, add:
BATCH_SIZE = 10  # Process files in batches
CHUNK_SIZE = 500  # Smaller chunks
```

### Slow Indexing

```python
# Skip large files
if file_path.stat().st_size > 5 * 1024 * 1024:  # 5MB
    continue

# Use GPU if available
device = 'cuda' if torch.cuda.is_available() else 'cpu'
```

### Poor Search Results

```bash
# Adjust parameters
chunk_size = 1000    # Try 800-1500
overlap = 100        # Try 50-200
top_k = 10          # Return more results

# Use hybrid search (semantic + keyword)
```

---

## 🎯 Optimization Tips

### For Large Codebases (>10K files)

1. **Use Qdrant instead of ChromaDB** (better performance)
2. **Enable GPU** for faster embeddings
3. **Batch processing**:
   ```python
   for batch in chunks(files, 100):
       process_batch(batch)
   ```
4. **Incremental indexing** (only changed files)

### For Geospatial Code

```python
# Add domain metadata
metadata = {
    'has_gee': 'ee.' in content,
    'sensors': detect_sensors(content),
    'indices': detect_indices(content),
    'has_ml': any(model in content for model in ['CNN', 'LSTM', 'RF'])
}
```

### For Multi-language Projects

```python
CODE_EXTENSIONS = {
    '.py': 'python',
    '.js': 'javascript', 
    '.java': 'java',
    '.cpp': 'cpp',
    '.go': 'go',
    # Add your languages
}
```

---

## 📊 Monitoring & Maintenance

### Check Index Status

```python
# ChromaDB
import chromadb
client = chromadb.HttpClient(host='localhost', port=8000)
coll = client.get_collection("legacy_codebase")
print(f"Total chunks: {coll.count()}")

# Qdrant
from qdrant_client import QdrantClient
client = QdrantClient(host="localhost", port=6333)
print(client.get_collections())
```

### Reindex After Major Changes

```bash
# In Claude Code:
"Reindex the codebase at /path/to/code"

# Or via CLI:
python mcp_code_rag.py
# Call index_codebase tool
```

### Backup Vector Database

```bash
# ChromaDB
tar -czf chroma_backup.tar.gz ~/chroma_data/

# Qdrant
docker exec qdrant qdrant-backup create
```

---

## 🔐 Security Considerations

### Local Setup (Most Secure)

- ✅ No data leaves your machine
- ✅ No API keys needed (after initial Ollama download)
- ✅ Works offline

### Remote Server

```bash
# Use SSH tunnel
ssh -L 8000:localhost:8000 user@gpu-server

# Or add authentication to FastAPI
from fastapi.security import HTTPBearer
# (See full guide for implementation)
```

### API Keys

```bash
# Never commit .env files
echo ".env" >> .gitignore

# Use environment variables
export OPENAI_API_KEY="sk-..."
export RAG_SERVER_URL="http://localhost:8000"
```

---

## 📚 Resource Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| CPU | 4 cores | 8+ cores |
| RAM | 16 GB | 32 GB |
| GPU | None | NVIDIA 8GB+ |
| Disk | 10 GB | 20 GB SSD |
| Network | N/A (local) | 1 Gbps (remote) |

### Model Sizes

- `nomic-embed-text`: 274 MB
- `all-MiniLM-L6-v2`: 90 MB
- `phi3:medium`: 7.9 GB
- ChromaDB: ~2x size of indexed text
- Qdrant: ~1.5x size of indexed text

---

## 🚀 Performance Benchmarks

| Task | Without RAG | With RAG | Speedup |
|------|-------------|----------|---------|
| Find function | 30-60s | 2-3s | 10-20x |
| Understand API | 15-30s | 1-2s | 15x |
| Find endpoints | 60-120s | 3-5s | 20-40x |

---

## 📖 Key Concepts

### Embeddings
- Vector representation of text
- Similar meanings = similar vectors
- Dimension: 384 (MiniLM), 768 (base models), 1536+ (large)

### Vector Database
- Stores and searches embeddings efficiently
- Uses approximate nearest neighbor (ANN) algorithms
- ChromaDB: Simple, SQLite-based
- Qdrant: Production-ready, HNSW index

### Chunking
- Split code into manageable pieces
- Balance: too small = lost context, too large = diluted meaning
- Best: 800-1500 characters for code

### MCP (Model Context Protocol)
- Standard for AI tool integration
- Like LSP but for AI assistants
- Exposes functions Claude Code can call

---

## ✅ Quick Checklist

Before starting:
- [ ] Docker installed and running
- [ ] Python 3.8+ available
- [ ] 10GB+ free disk space
- [ ] Port 8000 or 6333 available

After setup:
- [ ] Vector DB running (check with curl)
- [ ] Ollama models downloaded
- [ ] MCP server executable
- [ ] `.mcp.json` configured with absolute paths
- [ ] Test indexing with small directory first

---

## 🆘 Getting Help

1. **Check logs**:
   ```bash
   docker logs chromadb
   docker logs qdrant
   claude-code --verbose
   ```

2. **Test components individually**:
   ```bash
   # Test vector DB
   curl http://localhost:8000/api/v1/heartbeat
   
   # Test MCP server
   python mcp_code_rag.py
   
   # Test embeddings
   ollama run nomic-embed-text "test"
   ```

3. **Common issues**:
   - Port conflicts → Use different ports
   - Path errors → Use absolute paths
   - Memory errors → Reduce batch size
   - Slow performance → Enable GPU

---

## 🔗 Quick Links

- **Full Guide**: `RAG_LEGACY_CODE_SETUP_GUIDE.md`
- **MCP Docs**: https://modelcontextprotocol.io
- **Ollama**: https://ollama.com
- **ChromaDB**: https://trychroma.com
- **Qdrant**: https://qdrant.tech

---

**Last Updated**: November 2024  
**Version**: 1.0

# GeoRAG Usage Guide

**Daily operations, search patterns, and troubleshooting for the GeoRAG semantic code search system.**

---

## Table of Contents

- [Quick Reference](#quick-reference)
- [Starting and Stopping Services](#starting-and-stopping-services)
- [Searching Code](#searching-code)
- [Managing Collections](#managing-collections)
- [Common Search Patterns](#common-search-patterns)
- [Troubleshooting](#troubleshooting)
- [Best Practices](#best-practices)

---

## Quick Reference

### Start Services
```bash
cd /fs1/tor_project/geo-rag
docker-compose up -d
```

### Check Status
```bash
# Via MCP (in Claude Code)
mcp__geo-rag__check_server_status()

# Via API
curl http://localhost:8001/health
```

### Search Code
```bash
# Via MCP (in Claude Code)
mcp__geo-rag__search_code("NDVI calculation", "drought", 5)

# Via API
curl -X POST http://localhost:8001/search \
  -H "Content-Type: application/json" \
  -d '{"query": "NDVI calculation", "collection": "drought", "top_k": 5}'
```

### Stop Services
```bash
docker-compose stop
```

---

## Starting and Stopping Services

### Start All Services

```bash
# Navigate to project directory
cd /fs1/tor_project/geo-rag

# Start Docker containers (detached mode)
docker-compose up -d

# Verify services are running
docker-compose ps
```

**Expected Output**:
```
NAME                COMMAND                  SERVICE             STATUS              PORTS
geo-rag-chromadb-1  "uvicorn chromadb.ap…"   chromadb            running             0.0.0.0:8000->8000/tcp
geo-rag-rag_api-1   "uvicorn rag_server:…"   rag_api             running             0.0.0.0:8001->8001/tcp
```

### Check Service Health

```bash
# Check ChromaDB
curl http://localhost:8000/api/v2/heartbeat
# Expected: {"nanosecond heartbeat": 1234567890}

# Check RAG API
curl http://localhost:8001/health
# Expected: {"status":"healthy","chromadb_connected":true,...}
```

### View Logs

```bash
# View all logs
docker-compose logs

# Follow logs in real-time
docker-compose logs -f

# View specific service logs
docker-compose logs rag_api
docker-compose logs chromadb

# View last 50 lines
docker-compose logs --tail=50
```

### Restart Services

```bash
# Restart all services
docker-compose restart

# Restart specific service
docker-compose restart rag_api
docker-compose restart chromadb
```

### Stop Services

```bash
# Stop all services (preserves data)
docker-compose stop

# Stop and remove containers (preserves data)
docker-compose down

# Stop and remove everything including volumes (deletes data!)
docker-compose down -v  # ⚠️ WARNING: This deletes all indexed collections!
```

---

## Searching Code

### Using MCP Tools in Claude Code

The recommended way to search is through Claude Code using MCP tools:

```python
# 1. Check server status
mcp__geo-rag__check_server_status()

# 2. List available collections
mcp__geo-rag__list_collections()

# 3. Search a specific collection
mcp__geo-rag__search_code(
    query="NDVI calculation from Sentinel-2",
    collection="drought",
    top_k=5
)

# 4. Search across all collections (omit collection parameter)
mcp__geo-rag__search_code(
    query="machine learning model training",
    top_k=10
)
```

### Using REST API Directly

```bash
# Search specific collection
curl -X POST http://localhost:8001/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "NDVI calculation from Sentinel-2",
    "collection": "drought",
    "top_k": 5
  }'

# Search all collections
curl -X POST http://localhost:8001/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "machine learning model training",
    "top_k": 10
  }'
```

### Understanding Search Results

Search results include:

```json
{
  "results": [
    {
      "file_path": "doae_drought_project/zonal_ndvi_generator.py",
      "chunk_index": 3,
      "start_line": 45,
      "end_line": 78,
      "content": "def calculate_ndvi(self, image): ...",
      "distance": 0.087,
      "relevance_percent": 8.7,
      "metadata": {
        "language": "python",
        "sensor": "Sentinel-2",
        "index": "NDVI",
        "node_type": "FunctionDef",
        "node_name": "calculate_ndvi",
        "parent_class": "ZonalNdviGenerator"
      }
    }
  ],
  "total_results": 5,
  "query": "NDVI calculation from Sentinel-2",
  "collection": "drought"
}
```

**Field Descriptions**:
- `file_path`: Location of code file
- `start_line`/`end_line`: Line numbers in file
- `content`: The code chunk (complete function/class)
- `distance`: Cosine distance (lower = better, can be negative)
- `relevance_percent`: Similarity percentage (higher = better)
- `metadata`: Extracted semantic information

---

## Managing Collections

### List All Collections

```bash
# Via MCP
mcp__geo-rag__list_collections()

# Via API
curl http://localhost:8001/collections
```

**Response**:
```json
{
  "collections": [
    {"name": "drought", "count": 1300},
    {"name": "burnscars", "count": 1851},
    {"name": "sugarcane", "count": 145},
    {"name": "foresttype", "count": 2029},
    {"name": "carbon_credit", "count": 405}
  ],
  "total": 5
}
```

### Index New Codebase

```bash
# Via MCP
mcp__geo-rag__index_codebase(
    directory="/code/my_project",
    collection="my_project"
)

# Via API
curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": "/code/my_project",
    "collection": "my_project"
  }'
```

**Response**:
```json
{
  "status": "success",
  "collection": "my_project",
  "files_processed": 42,
  "files_skipped": 0,
  "total_chunks": 856
}
```

### Re-Index Existing Collection

To update an existing collection with code changes:

```bash
# Delete old collection first
curl -X DELETE http://localhost:8001/collection/drought

# Re-index
curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": "/code/doae_drought_project",
    "collection": "drought"
  }'
```

---

## Common Search Patterns

### Geospatial Queries

#### Vegetation Indices
```bash
# NDVI
"NDVI calculation"
"normalized difference vegetation index"
"calculate NDVI from Sentinel-2 B4 and B8"

# EVI
"enhanced vegetation index"
"EVI formula implementation"

# SAVI
"soil adjusted vegetation index"
"SAVI calculation with L factor"

# NDWI
"normalized difference water index"
"water detection using NDWI"
```

#### Satellite Sensors
```bash
# Sentinel-2
"Sentinel-2 band selection"
"Sentinel-2 cloud masking"
"composite Sentinel-2 images"

# Sentinel-1
"Sentinel-1 SAR preprocessing"
"VV VH polarization"
"SAR backscatter calculation"

# Landsat
"Landsat 8 surface reflectance"
"Landsat TOA correction"

# MODIS
"MODIS vegetation product"
"MODIS temporal compositing"
```

#### Earth Engine Operations
```bash
# Reducers
"Earth Engine reducer for mean"
"temporal aggregation with reducer"
"spatial statistics using reducer"

# Filtering
"filter image collection by date"
"spatial filter by geometry"
"cloud cover filtering"

# Compositing
"median composite"
"quality mosaic"
"temporal reduction"
```

### Machine Learning Queries

#### Model Architectures
```bash
# CNN
"convolutional neural network implementation"
"CNN architecture for image classification"
"Conv2D layers configuration"

# LSTM
"LSTM model for time series"
"sequence prediction with LSTM"
"bidirectional LSTM"

# Combined
"CNN LSTM hybrid model"
"spatial temporal feature extraction"

# Traditional ML
"random forest classifier"
"XGBoost training"
"support vector machine"
```

#### Training & Evaluation
```bash
# Training
"model training loop"
"batch training implementation"
"loss function definition"

# Evaluation
"model evaluation metrics"
"confusion matrix calculation"
"accuracy assessment"

# Data Preprocessing
"data normalization"
"feature scaling"
"train test split"
```

### Data Processing Queries

#### I/O Operations
```bash
"read GeoTIFF file"
"save raster output"
"export to Google Drive"
"write CSV results"
```

#### Transformations
```bash
"raster clipping by boundary"
"reproject to WGS84"
"resample image resolution"
"convert vector to raster"
```

#### Pipeline Operations
```bash
"data preprocessing pipeline"
"batch processing script"
"orchestration workflow"
"parallel processing implementation"
```

---

## Troubleshooting

### Service Issues

#### Services Won't Start

```bash
# Check Docker daemon
sudo systemctl status docker

# Check port availability
sudo lsof -i :8000  # ChromaDB
sudo lsof -i :8001  # RAG API

# Check Docker logs for errors
docker-compose logs --tail=100

# Rebuild containers
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

#### ChromaDB Connection Errors

```bash
# Verify ChromaDB is running
curl http://localhost:8000/api/v2/heartbeat

# Check data directory permissions
ls -la data/chroma_data/

# Restart ChromaDB
docker-compose restart chromadb
```

#### GPU Not Detected

```bash
# Check GPU availability in container
docker exec -it geo-rag-rag_api-1 nvidia-smi

# CPU mode is acceptable - performance impact minimal for small queries
# GPU mainly helps for large batch indexing
```

### Search Issues

#### No Results Found

**Possible causes**:
1. Collection not indexed
2. Query too specific
3. Code doesn't contain matching patterns

**Solutions**:
```bash
# 1. Verify collection exists
mcp__geo-rag__list_collections()

# 2. Try broader query
# Instead of: "calculate NDVI from Sentinel-2 B4 and B8 bands"
# Try: "NDVI calculation"

# 3. Search all collections instead of specific one
mcp__geo-rag__search_code("NDVI", top_k=10)  # Omit collection parameter

# 4. Increase number of results
mcp__geo-rag__search_code("NDVI", "drought", top_k=20)
```

#### Poor Relevance Scores

**Improve relevance by**:

1. **Be more specific**:
   - ❌ "model"
   - ✅ "CNN LSTM model for drought prediction"

2. **Use domain terminology**:
   - ❌ "vegetation calculation"
   - ✅ "NDVI normalized difference vegetation index"

3. **Include context**:
   - ❌ "training"
   - ✅ "machine learning model training with validation split"

4. **Try different phrasings**:
   ```bash
   # Try multiple variations
   "NDVI calculation"
   "compute normalized difference vegetation index"
   "calculate vegetation index from NIR and red bands"
   ```

#### Search Too Slow

```bash
# Reduce number of results
top_k=3  # Instead of 10 or 20

# Search specific collection instead of all
collection="drought"  # Instead of searching all 5 collections

# Check server resources
docker stats

# Restart services to clear memory
docker-compose restart
```

### MCP Integration Issues

#### Tools Not Available in Claude Code

```bash
# 1. Verify MCP client runs
source venv_mcp/bin/activate
python mcp_client.py
# Should see: Server started successfully

# 2. Check .mcp.json configuration
cat ~/.config/claude-code/.mcp.json
# Verify all paths are absolute

# 3. Restart Claude Code
# Close and reopen Claude Code application

# 4. Check MCP server logs
# Look for errors in Claude Code interface
```

#### Connection Refused Errors

```bash
# 1. Verify RAG server is accessible
curl http://localhost:8001/health

# 2. Check if services are running
docker-compose ps

# 3. Update RAG_SERVER_URL in mcp_client.py
# Make sure it points to correct host:port
```

---

## Best Practices

### Search Query Tips

1. **Start Broad, Then Narrow**
   ```bash
   # Start with broad query
   "NDVI"

   # Then get specific if needed
   "NDVI calculation from Sentinel-2"
   ```

2. **Use Multiple Keywords**
   ```bash
   # Good: Includes multiple relevant terms
   "CNN LSTM time series drought prediction"

   # Less effective: Single term
   "model"
   ```

3. **Include Function/Class Names**
   ```bash
   # If you remember partial names
   "ZonalNdviGenerator calculate"
   "ModelLoader load_model"
   ```

4. **Think Like the Code**
   ```bash
   # Good: Uses technical terms from code
   "Earth Engine reducer for temporal mean"

   # Less effective: Plain English
   "average values over time"
   ```

### Collection Organization

1. **Use Domain-Based Collections**
   - ✅ Separate collections: `drought`, `foresttype`, `burnscars`
   - ❌ Single massive collection: `all_code`

   **Why**: Faster searches, better relevance, easier maintenance

2. **Naming Conventions**
   - Use lowercase
   - Use underscores for multi-word names
   - Be descriptive: `carbon_credit` not `cc`

3. **Re-Index After Major Changes**
   - After adding new features
   - After refactoring
   - After bug fixes to key functions

### Performance Optimization

1. **Limit Search Results**
   ```bash
   # For quick exploration
   top_k=3

   # For comprehensive search
   top_k=10

   # Rarely need more than 20
   ```

2. **Search Specific Collections**
   ```bash
   # Faster: Search where you know the code is
   collection="drought"

   # Slower: Search all collections
   # (Only when necessary)
   ```

3. **Monitor Resource Usage**
   ```bash
   # Check Docker resource usage
   docker stats

   # Check database size
   du -sh data/chroma_data/
   ```

### Maintenance Schedule

**Daily**:
- Check service health: `curl http://localhost:8001/health`

**Weekly**:
- Review logs: `docker-compose logs --tail=100`
- Check disk usage: `df -h`

**After Code Changes**:
- Re-index affected collections

**Monthly**:
- Backup ChromaDB data (see MAINTENANCE.md)
- Review and clean old collections

---

## Example Workflows

### Workflow 1: Finding Specific Function

```bash
# 1. Search for function by name or purpose
mcp__geo-rag__search_code(
    "calculate_ndvi function",
    "drought",
    5
)

# 2. Review results, note file path and line numbers

# 3. Open file in editor
# File: doae_drought_project/zonal_ndvi_generator.py:45-78

# 4. Navigate to specific lines for context
```

### Workflow 2: Understanding a Feature

```bash
# 1. Broad search for feature area
mcp__geo-rag__search_code(
    "drought prediction pipeline",
    top_k=10
)

# 2. Review multiple results to understand flow

# 3. Narrow down to specific components
mcp__geo-rag__search_code(
    "drought prediction model training",
    "drought",
    5
)

# 4. Find related preprocessing
mcp__geo-rag__search_code(
    "drought data preprocessing",
    "drought",
    5
)
```

### Workflow 3: Finding Similar Patterns

```bash
# 1. Find implementation in one domain
mcp__geo-rag__search_code(
    "NDVI calculation Sentinel-2",
    "drought",
    3
)

# 2. Search other domains for similar pattern
mcp__geo-rag__search_code(
    "NDVI calculation Sentinel-2",
    "foresttype",
    3
)

# 3. Compare implementations for consistency
```

### Workflow 4: Indexing New Project

```bash
# 1. Start services
docker-compose up -d

# 2. Index new codebase
mcp__geo-rag__index_codebase(
    "/code/new_project",
    "new_project"
)

# 3. Verify indexing
mcp__geo-rag__list_collections()

# 4. Test search
mcp__geo-rag__search_code(
    "main function",
    "new_project",
    3
)

# 5. If results poor, consider re-indexing or checking code quality
```

---

## Getting Help

### Resources

- **Setup Guide**: `doc/RAG_LEGACY_CODE_SETUP_GUIDE.md`
- **Maintenance Guide**: `doc/MAINTENANCE.md`
- **MCP Setup**: `doc/MCP_CLAUDE_CODE_SETUP.md`
- **Quick Reference**: `doc/RAG_QUICK_REFERENCE.md`
- **Task Tracker**: `task-breakdown/TASK_TRACKER.md`

### Common Error Messages

| Error | Cause | Solution |
|-------|-------|----------|
| `Connection refused` | Services not running | `docker-compose up -d` |
| `Collection not found` | Collection not indexed | Index collection first |
| `ChromaDB not connected` | ChromaDB service down | `docker-compose restart chromadb` |
| `Out of memory` | Indexing too many files | Reduce batch size, add more RAM |
| `MCP tools not found` | Claude Code config issue | Check `.mcp.json` paths |

---

**Last Updated**: 2025-11-30 | **Version**: 1.0

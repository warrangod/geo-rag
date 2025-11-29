# Claude Code MCP Configuration Guide

## Overview
This guide explains how to configure Claude Code to use the GeoRAG MCP server for semantic code search.

## Prerequisites
- RAG server running (`docker-compose up -d`)
- MCP client dependencies installed (fastmcp, httpx)
- Virtual environment created at `/fs1/tor_project/geo-rag/venv_mcp/`

## Configuration Steps

### Step 1: MCP Configuration Location (Official Documentation)

According to the official Claude Code documentation, MCP servers can be configured at:

**Project-scoped** (Recommended - Shared with team via version control):
```bash
/fs1/tor_project/geo-rag/.mcp.json
```

**User-scoped** (Available across all projects):
```bash
~/.config/claude-code/.mcp.json  # Linux
~/Library/Application Support/claude-code/.mcp.json  # macOS
%APPDATA%\claude-code\.mcp.json  # Windows
```

### Step 2: GeoRAG Server Configuration (Already Created)

The configuration file has been created at `/fs1/tor_project/geo-rag/.mcp.json`:

```json
{
  "mcpServers": {
    "geo-rag": {
      "command": "/fs1/tor_project/geo-rag/venv_mcp/bin/python",
      "args": [
        "/fs1/tor_project/geo-rag/mcp_client.py"
      ],
      "env": {
        "RAG_SERVER_URL": "http://localhost:8001",
        "PYTHONUNBUFFERED": "1"
      }
    }
  }
}
```

**Key Configuration Details:**
- Uses absolute path to virtual environment Python
- Sets `PYTHONUNBUFFERED=1` for real-time output (recommended by official docs)
- Configures RAG server URL as environment variable
- Project-scoped configuration (shareable with team)

### Step 3: Restart Claude Code

After updating the configuration:
1. Save the `.mcp.json` file
2. Restart Claude Code completely (close and reopen)
3. Claude Code will automatically connect to the MCP server on startup

### Step 4: Verify Configuration

After restart, you should see the GeoRAG tools available in Claude Code:

1. **check_server_status** - Check RAG server health
2. **list_collections** - List all indexed code collections
3. **index_codebase** - Index a directory for semantic search
4. **search_code** - Search for code using natural language

## Testing the Integration

### Test 1: Check Server Status
Ask Claude Code:
```
"Check the GeoRAG server status"
```

Expected response:
- Server status: healthy
- ChromaDB: Connected
- Embedding model info
- Device (CPU/GPU)

### Test 2: List Collections
Ask Claude Code:
```
"List all indexed code collections"
```

Expected response:
- Collection name: test_drought
- Chunk count: 457
- Source path and metadata

### Test 3: Search for Code
Ask Claude Code:
```
"Search for NDVI calculation code in the test_drought collection"
```

Expected response:
- Relevant code snippets
- File paths and line numbers
- Geospatial metadata (sensors, indices)

## Available MCP Tools

### 1. check_server_status()
**Purpose:** Verify RAG server health and configuration

**Example:**
```
"What's the status of the RAG server?"
```

### 2. list_collections()
**Purpose:** Show all indexed code collections

**Example:**
```
"What code collections are indexed?"
```

### 3. search_code(query, collection, top_k)
**Purpose:** Semantic search across code

**Parameters:**
- `query`: Natural language search query
- `collection`: Collection name (default: "codebase")
- `top_k`: Number of results (default: 5, max: 50)

**Examples:**
```
"Find NDVI calculations from Sentinel-2"
"Search for CNN-LSTM models in the drought collection"
"Show me Earth Engine reducer code"
```

### 4. index_codebase(directory, collection)
**Purpose:** Index a new codebase directory

**Parameters:**
- `directory`: Path relative to /code in Docker (e.g., "doae_drought_project")
- `collection`: Collection name (e.g., "drought")

**Examples:**
```
"Index the sugarcane_burn_scars directory as 'burnscars' collection"
"Index the current directory as 'full_codebase'"
```

## Troubleshooting

### Issue: Claude Code doesn't see the tools

**Solutions:**
1. Check `.mcp.json` syntax is valid JSON
2. Verify all paths are absolute (not relative)
3. Ensure virtual environment exists at specified path
4. Restart Claude Code completely
5. Check Claude Code logs for MCP connection errors

**Verify manually:**
```bash
# Test MCP client directly
/fs1/tor_project/geo-rag/venv_mcp/bin/python /fs1/tor_project/geo-rag/mcp_client.py
```

### Issue: "Cannot connect to RAG server"

**Solutions:**
1. Check Docker containers are running:
   ```bash
   docker-compose ps
   ```

2. Verify server health:
   ```bash
   curl http://localhost:8001/health
   ```

3. Check logs:
   ```bash
   docker-compose logs rag-api
   ```

### Issue: Search returns no results

**Solutions:**
1. Verify collection exists: `list_collections`
2. Check collection was indexed successfully
3. Try broader search queries
4. Increase `top_k` parameter for more results

## Remote Server Configuration

If the RAG server is on a different machine:

```json
{
  "mcpServers": {
    "geo-rag": {
      "command": "/path/to/venv_mcp/bin/python",
      "args": [
        "/path/to/mcp_client.py"
      ],
      "env": {
        "RAG_SERVER_URL": "http://<SERVER_IP>:8001"
      }
    }
  }
}
```

Replace `<SERVER_IP>` with the actual server IP address.

## Security Considerations

### Local Setup
- No authentication needed for localhost
- All traffic stays on local machine

### Remote Setup
- Consider adding HTTP Basic Auth to FastAPI server
- Use SSH tunnels for encrypted communication:
  ```bash
  ssh -L 8001:localhost:8001 user@remote-server
  ```
- Never expose port 8001 directly to the internet

## Performance Tips

1. **First search is slow:** Embedding model loads on first request (~5-10 seconds)
2. **Subsequent searches are fast:** Model stays loaded in memory
3. **Large collections:** Consider indexing project-by-project instead of full codebase
4. **GPU acceleration:** If available, significantly speeds up embedding generation

## Example Workflow

```
User: "Check if the RAG server is healthy"
Claude: [Uses check_server_status tool]
        "The RAG server is healthy and running on CPU..."

User: "What collections are available?"
Claude: [Uses list_collections tool]
        "Found 1 collection: test_drought with 457 chunks..."

User: "Search for NDVI calculation code"
Claude: [Uses search_code tool with query="NDVI calculation"]
        "Found 3 relevant results:
        1. File: doae_drought_project/ndvi.py, lines 45-67
           Contains: Sentinel-2, NDVI index
           [code snippet]..."

User: "Index the sugarcane project"
Claude: [Uses index_codebase tool]
        "Indexing complete! Processed 25 files, 1,234 chunks..."
```

## Next Steps

After successful configuration:
1. Complete Task 2.6: Test Complete Workflow
2. Move to Phase 3: Index full codebase
3. Configure network access (Phase 4)

## References

- FastMCP Documentation: https://gofastmcp.com
- MCP Specification: https://modelcontextprotocol.io
- Project Documentation: `/fs1/tor_project/geo-rag/doc/`

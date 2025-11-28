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

# Client Machine Setup Guide

**Complete guide for setting up client machines to access the remote GeoRAG server.**

---

## Quick Setup (Automated)

### Using Setup Script

```bash
# Download and run setup script
curl -O http://YOUR_SERVER_IP:8001/static/setup_client.sh
chmod +x setup_client.sh

# Run with default server IP
./setup_client.sh

# Or specify server IP
RAG_SERVER_IP=YOUR_SERVER_IP ./setup_client.sh
```

**What the script does**:
1. ✅ Checks Python version (3.9+ required)
2. ✅ Creates project directory
3. ✅ Sets up virtual environment
4. ✅ Installs dependencies (fastmcp, httpx)
5. ✅ Creates MCP client script
6. ✅ Tests server connection
7. ✅ Generates Claude Code configuration
8. ✅ Provides next steps

---

## Manual Setup

### Prerequisites

- **Python**: 3.9 or higher
- **Network Access**: Can reach server IP:8001
- **Claude Code**: Installed and running

### Step 1: Create Project Directory

```bash
# Create directory for client files
mkdir -p ~/geo-rag-client
cd ~/geo-rag-client
```

### Step 2: Create Virtual Environment

```bash
# Create virtual environment
python3 -m venv venv_mcp

# Activate virtual environment
source venv_mcp/bin/activate  # Linux/macOS
# OR
venv_mcp\Scripts\activate     # Windows
```

### Step 3: Install Dependencies

```bash
# Upgrade pip
pip install --upgrade pip

# Install required packages
pip install fastmcp httpx

# Verify installation
pip list | grep -E "fastmcp|httpx"
```

**Expected output**:
```
fastmcp    2.13.1
httpx      0.28.1
```

### Step 4: Create MCP Client Script

Create `mcp_client.py`:

```python
#!/usr/bin/env python3
"""
MCP Client for GeoRAG - Semantic Code Search
Connects to RAG server for code indexing and search via MCP protocol
"""

import asyncio
import os
import httpx
from fastmcp import FastMCP

# Server configuration
RAG_SERVER_URL = os.getenv("RAG_SERVER_URL", "http://YOUR_SERVER_IP:8001")
REQUEST_TIMEOUT = 30.0

# Initialize MCP server
mcp = FastMCP("GeoRAG Code Search")


@mcp.tool()
async def index_codebase(directory: str, collection: str = "codebase") -> dict:
    """
    Index a codebase directory for semantic search.

    Args:
        directory: Path to directory (relative to /code in server, or absolute path)
        collection: Name for the collection (default: codebase)

    Returns:
        Status message with indexing statistics
    """
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.post(
            f"{RAG_SERVER_URL}/index",
            json={"directory": directory, "collection": collection}
        )
        response.raise_for_status()
        return response.json()


@mcp.tool()
async def search_code(
    query: str,
    collection: str = None,
    top_k: int = 5
) -> dict:
    """
    Search for relevant code using semantic similarity.

    Args:
        query: Natural language search query
        collection: Collection name to search (optional, searches all if not specified)
        top_k: Number of results to return (default: 5, max: 50)

    Returns:
        Formatted search results with code snippets
    """
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        payload = {"query": query, "top_k": top_k}
        if collection:
            payload["collection"] = collection

        response = await client.post(
            f"{RAG_SERVER_URL}/search",
            json=payload
        )
        response.raise_for_status()
        return response.json()


@mcp.tool()
async def list_collections() -> dict:
    """
    List all indexed code collections.

    Returns:
        List of collection names with statistics
    """
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(f"{RAG_SERVER_URL}/collections")
        response.raise_for_status()
        return response.json()


@mcp.tool()
async def check_server_status() -> dict:
    """
    Check RAG server health and configuration.

    Returns:
        Server status information
    """
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(f"{RAG_SERVER_URL}/health")
        response.raise_for_status()
        return response.json()


if __name__ == "__main__":
    mcp.run()
```

Make executable:
```bash
chmod +x mcp_client.py
```

### Step 5: Test Server Connection

```bash
# Test RAG server
curl http://YOUR_SERVER_IP:8001/health

# Expected response:
# {"status":"healthy","chromadb_connected":true,...}
```

If connection fails, verify:
- Server is running: `docker-compose ps`
- Firewall allows port 8001
- Network connectivity: `ping YOUR_SERVER_IP`

### Step 6: Test MCP Client

```bash
# Activate virtual environment if not already active
source venv_mcp/bin/activate

# Set server URL
export RAG_SERVER_URL="http://YOUR_SERVER_IP:8001"

# Test MCP client
python3 mcp_client.py

# You should see: "Server started successfully"
# Press Ctrl+C to stop
```

### Step 7: Configure Claude Code

#### Find Claude Code Configuration Directory

**Linux**: `~/.config/claude-code/`
**macOS**: `~/Library/Application Support/Claude Code/`
**Windows**: `%APPDATA%\Claude Code\`

#### Create/Edit .mcp.json

Create or edit `~/.config/claude-code/.mcp.json`:

```json
{
  "mcpServers": {
    "geo-rag": {
      "command": "/absolute/path/to/venv_mcp/bin/python",
      "args": [
        "/absolute/path/to/mcp_client.py"
      ],
      "env": {
        "RAG_SERVER_URL": "http://YOUR_SERVER_IP:8001"
      }
    }
  }
}
```

**Important**: Use absolute paths!

Get absolute paths:
```bash
# Get absolute path to Python
realpath venv_mcp/bin/python

# Get absolute path to mcp_client.py
realpath mcp_client.py
```

Example:
```json
{
  "mcpServers": {
    "geo-rag": {
      "command": "/home/username/geo-rag-client/venv_mcp/bin/python",
      "args": [
        "/home/username/geo-rag-client/mcp_client.py"
      ],
      "env": {
        "RAG_SERVER_URL": "http://YOUR_SERVER_IP:8001"
      }
    }
  }
}
```

### Step 8: Restart Claude Code

1. Close Claude Code completely
2. Reopen Claude Code
3. MCP tools should now be available

### Step 9: Verify MCP Tools

In Claude Code, test the MCP tools:

```python
# Check server status
mcp__geo-rag__check_server_status()

# List collections
mcp__geo-rag__list_collections()

# Search code
mcp__geo-rag__search_code("NDVI calculation", "drought", 5)
```

---

## Client Checklist

Use this checklist for each new client machine:

- [ ] **Prerequisites**
  - [ ] Python 3.9+ installed
  - [ ] Can access server IP (YOUR_SERVER_IP)
  - [ ] Claude Code installed

- [ ] **Setup**
  - [ ] Created project directory
  - [ ] Created virtual environment: `venv_mcp`
  - [ ] Activated virtual environment
  - [ ] Installed fastmcp: `pip install fastmcp`
  - [ ] Installed httpx: `pip install httpx`
  - [ ] Created `mcp_client.py`
  - [ ] Made script executable: `chmod +x`

- [ ] **Testing**
  - [ ] Server accessible: `curl http://YOUR_SERVER_IP:8001/health`
  - [ ] MCP client runs: `python3 mcp_client.py`
  - [ ] No errors in output

- [ ] **Claude Code Integration**
  - [ ] Found config directory
  - [ ] Created/edited `.mcp.json`
  - [ ] Used absolute paths
  - [ ] Restarted Claude Code
  - [ ] MCP tools visible in Claude Code

- [ ] **Verification**
  - [ ] `check_server_status()` works
  - [ ] `list_collections()` works
  - [ ] `search_code()` returns results
  - [ ] All tools respond correctly

---

## Multiple Client Machines

### Tracking Client Deployments

Maintain a record of client machines:

| Machine | User | IP | Status | Date Setup | Notes |
|---------|------|----|----|------------|-------|
| workstation-01 | alice | 172.16.99.50 | ✅ Active | 2025-11-30 | Primary dev |
| laptop-02 | bob | 172.16.99.51 | ✅ Active | 2025-11-30 | Remote |
| server-03 | charlie | 172.16.99.52 | ⬜ Pending | | To setup |

### Bulk Client Setup

For multiple machines, use configuration management:

#### Using Ansible

Create `playbook.yml`:

```yaml
---
- name: Setup GeoRAG Client
  hosts: clients
  vars:
    rag_server_ip: "YOUR_SERVER_IP"
    rag_server_port: 8001
    install_dir: "{{ ansible_env.HOME }}/geo-rag-client"

  tasks:
    - name: Create project directory
      file:
        path: "{{ install_dir }}"
        state: directory

    - name: Create virtual environment
      command: python3 -m venv {{ install_dir }}/venv_mcp
      args:
        creates: "{{ install_dir }}/venv_mcp"

    - name: Install Python packages
      pip:
        name:
          - fastmcp
          - httpx
        virtualenv: "{{ install_dir }}/venv_mcp"

    - name: Copy MCP client script
      copy:
        src: mcp_client.py
        dest: "{{ install_dir }}/mcp_client.py"
        mode: '0755'

    - name: Create Claude Code config directory
      file:
        path: "{{ ansible_env.HOME }}/.config/claude-code"
        state: directory

    - name: Configure MCP for Claude Code
      template:
        src: mcp.json.j2
        dest: "{{ ansible_env.HOME }}/.config/claude-code/.mcp.json"
```

Run:
```bash
ansible-playbook -i hosts.ini playbook.yml
```

---

## Troubleshooting

### Issue: Python Not Found

```bash
# Install Python 3.9+ (Ubuntu/Debian)
sudo apt update
sudo apt install python3 python3-pip python3-venv

# Install Python 3.9+ (macOS with Homebrew)
brew install python@3.9

# Verify installation
python3 --version
```

### Issue: Permission Denied

```bash
# Make script executable
chmod +x mcp_client.py

# Fix virtual environment permissions
chmod -R u+x venv_mcp/bin/
```

### Issue: Module Not Found

```bash
# Verify virtual environment is activated
which python3
# Should show: /path/to/venv_mcp/bin/python3

# If not, activate:
source venv_mcp/bin/activate

# Reinstall packages
pip install fastmcp httpx
```

### Issue: Cannot Connect to Server

```bash
# 1. Test network connectivity
ping YOUR_SERVER_IP

# 2. Test port accessibility
telnet YOUR_SERVER_IP 8001
# OR
nc -zv YOUR_SERVER_IP 8001

# 3. Test HTTP endpoint
curl -v http://YOUR_SERVER_IP:8001/health

# 4. Check firewall on client
sudo ufw status
```

### Issue: MCP Tools Not Showing in Claude Code

```bash
# 1. Verify .mcp.json syntax
cat ~/.config/claude-code/.mcp.json | python3 -m json.tool

# 2. Check paths are absolute
# Paths should start with / (Linux/macOS) or C:\ (Windows)

# 3. Test MCP client directly
source venv_mcp/bin/activate
python3 mcp_client.py

# 4. Check Claude Code logs
# Look for MCP-related errors

# 5. Restart Claude Code
# Completely close and reopen
```

### Issue: Search Returns No Results

```bash
# 1. Verify server has collections
curl http://YOUR_SERVER_IP:8001/collections

# 2. Test search via API
curl -X POST http://YOUR_SERVER_IP:8001/search \
  -H "Content-Type: application/json" \
  -d '{"query": "NDVI", "top_k": 5}'

# 3. Try different collection
mcp__geo-rag__search_code("your query", top_k=10)
# Omit collection to search all
```

---

## Advanced Configuration

### Using SSH Tunnel

For remote access over SSH:

```bash
# On client machine, create SSH tunnel
ssh -L 8001:localhost:8001 user@YOUR_SERVER_IP

# Keep tunnel running in background
ssh -fN -L 8001:localhost:8001 user@YOUR_SERVER_IP

# Update RAG_SERVER_URL to use localhost
export RAG_SERVER_URL="http://localhost:8001"
```

Update `.mcp.json`:
```json
{
  "mcpServers": {
    "geo-rag": {
      "env": {
        "RAG_SERVER_URL": "http://localhost:8001"
      }
    }
  }
}
```

### Custom Configuration Per User

Create user-specific config:

```bash
# Each user creates their own config
mkdir -p ~/.config/geo-rag
cat > ~/.config/geo-rag/client.conf << EOF
RAG_SERVER_URL=http://YOUR_SERVER_IP:8001
REQUEST_TIMEOUT=30
DEFAULT_COLLECTION=drought
DEFAULT_TOP_K=5
EOF

# Update mcp_client.py to read from config file
```

---

## Updating Clients

### Update MCP Client Script

```bash
# Pull latest version from server
cd ~/geo-rag-client
curl -O http://YOUR_SERVER_IP:8001/static/mcp_client.py
chmod +x mcp_client.py

# Restart Claude Code to load changes
```

### Update Dependencies

```bash
# Activate virtual environment
source venv_mcp/bin/activate

# Update packages
pip install --upgrade fastmcp httpx

# Verify versions
pip list | grep -E "fastmcp|httpx"
```

---

## Uninstalling

To remove GeoRAG client from a machine:

```bash
# 1. Remove project directory
rm -rf ~/geo-rag-client

# 2. Remove Claude Code configuration
rm ~/.config/claude-code/.mcp.json
# Or edit to remove geo-rag section

# 3. Restart Claude Code
```

---

## Support

**Documentation**:
- Server Setup: `doc/RAG_LEGACY_CODE_SETUP_GUIDE.md`
- Network Access: `doc/NETWORK_ACCESS_SETUP.md`
- Usage Guide: `doc/USAGE.md`
- Maintenance: `doc/MAINTENANCE.md`

**Server IP**: YOUR_SERVER_IP
**RAG API Port**: 8001
**ChromaDB Port**: 8000 (usually not needed for clients)

---

**Last Updated**: 2025-11-30 | **Version**: 1.0

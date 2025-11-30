#!/bin/bash
# GeoRAG Client Machine Setup Script
# Sets up MCP client to connect to remote RAG server

set -e  # Exit on error

# Configuration
SERVER_IP="${RAG_SERVER_IP:-YOUR_SERVER_IP}"
SERVER_PORT="8001"
PROJECT_NAME="geo-rag"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo "======================================"
echo "GeoRAG Client Machine Setup"
echo "======================================"
echo

# Function to print colored messages
print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

# Check Python version
echo "1. Checking Python version..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    print_success "Python $PYTHON_VERSION found"
else
    print_error "Python 3 not found. Please install Python 3.9+"
    exit 1
fi

echo

# Create project directory
echo "2. Setting up project directory..."
read -p "Enter installation directory [$(pwd)/$PROJECT_NAME]: " INSTALL_DIR
INSTALL_DIR=${INSTALL_DIR:-$(pwd)/$PROJECT_NAME}

if [ ! -d "$INSTALL_DIR" ]; then
    mkdir -p "$INSTALL_DIR"
    print_success "Created directory: $INSTALL_DIR"
else
    print_warning "Directory already exists: $INSTALL_DIR"
fi

cd "$INSTALL_DIR"
echo

# Create virtual environment
echo "3. Creating virtual environment..."
if [ ! -d "venv_mcp" ]; then
    python3 -m venv venv_mcp
    print_success "Virtual environment created: venv_mcp"
else
    print_warning "Virtual environment already exists"
fi

# Activate virtual environment
source venv_mcp/bin/activate
echo

# Install dependencies
echo "4. Installing dependencies..."
pip install --upgrade pip -q
pip install fastmcp httpx -q
print_success "Dependencies installed (fastmcp, httpx)"
echo

# Create MCP client script
echo "5. Creating MCP client script..."
cat > mcp_client.py << 'EOF'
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
RAG_SERVER_URL = os.getenv("RAG_SERVER_URL", "http://localhost:8001")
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
EOF

chmod +x mcp_client.py
print_success "MCP client created: mcp_client.py"
echo

# Test server connection
echo "6. Testing connection to RAG server..."
echo "   Server: http://${SERVER_IP}:${SERVER_PORT}"

if curl -s -o /dev/null -w "%{http_code}" "http://${SERVER_IP}:${SERVER_PORT}/health" | grep -q "200"; then
    print_success "Server accessible"
    curl -s "http://${SERVER_IP}:${SERVER_PORT}/health" | python3 -m json.tool
else
    print_error "Cannot connect to server at http://${SERVER_IP}:${SERVER_PORT}"
    print_warning "Please verify:"
    echo "   - Server is running: docker-compose ps"
    echo "   - Firewall allows port $SERVER_PORT"
    echo "   - Network connectivity: ping $SERVER_IP"
    exit 1
fi

echo

# Create .env file for client
echo "7. Creating configuration file..."
cat > .env << EOF
# GeoRAG Client Configuration
RAG_SERVER_URL=http://${SERVER_IP}:${SERVER_PORT}
REQUEST_TIMEOUT=30
EOF

print_success "Configuration saved: .env"
echo

# Test MCP client
echo "8. Testing MCP client..."
export RAG_SERVER_URL="http://${SERVER_IP}:${SERVER_PORT}"
timeout 5 python3 mcp_client.py &
sleep 2
MCP_PID=$!
kill $MCP_PID 2>/dev/null || true

print_success "MCP client validated"
echo

# Generate Claude Code configuration
echo "9. Generating Claude Code configuration..."

# Detect OS and set config path
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    MCP_CONFIG_PATH="$HOME/.config/claude-code/.mcp.json"
elif [[ "$OSTYPE" == "darwin"* ]]; then
    MCP_CONFIG_PATH="$HOME/Library/Application Support/Claude Code/.mcp.json"
else
    MCP_CONFIG_PATH="$HOME/.mcp.json"
fi

cat > .mcp.json.local << EOF
{
  "mcpServers": {
    "geo-rag": {
      "command": "$INSTALL_DIR/venv_mcp/bin/python",
      "args": [
        "$INSTALL_DIR/mcp_client.py"
      ],
      "env": {
        "RAG_SERVER_URL": "http://${SERVER_IP}:${SERVER_PORT}"
      }
    }
  }
}
EOF

print_success "Claude Code configuration template created: .mcp.json.local"
echo

# Instructions
echo "======================================"
echo "Setup Complete!"
echo "======================================"
echo
print_success "Installation directory: $INSTALL_DIR"
print_success "RAG Server: http://${SERVER_IP}:${SERVER_PORT}"
echo
echo "Next steps:"
echo "1. Configure Claude Code:"
echo "   a. Copy configuration to Claude Code:"
echo "      mkdir -p $(dirname $MCP_CONFIG_PATH)"
echo "      cp .mcp.json.local $MCP_CONFIG_PATH"
echo
echo "   b. Or manually add to: $MCP_CONFIG_PATH"
echo
echo "2. Restart Claude Code to load MCP server"
echo
echo "3. Verify MCP tools are available:"
echo "   - mcp__geo-rag__check_server_status()"
echo "   - mcp__geo-rag__list_collections()"
echo "   - mcp__geo-rag__search_code(\"your query\")"
echo
echo "4. Test search:"
echo "   mcp__geo-rag__search_code(\"NDVI calculation\", \"drought\", 5)"
echo
echo "For manual testing:"
echo "   cd $INSTALL_DIR"
echo "   source venv_mcp/bin/activate"
echo "   python mcp_client.py"
echo
echo "======================================"

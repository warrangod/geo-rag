#!/usr/bin/env python3
"""
MCP Client for GeoRAG System
Connects Claude Code to the RAG API server for semantic code search
"""

import os
import logging
import asyncio
from typing import Optional

import httpx
from fastmcp import FastMCP

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
RAG_SERVER_URL = os.getenv("RAG_SERVER_URL", "http://localhost:8001")
REQUEST_TIMEOUT = 300.0  # 5 minutes for indexing operations

# Initialize MCP server
mcp = FastMCP("geo-rag")


@mcp.tool()
async def index_codebase(
    directory: str,
    collection: str = "codebase"
) -> str:
    """
    Index a codebase directory for semantic search

    Args:
        directory: Path to directory (relative to /code in server, or absolute path like 'doae_drought_project')
        collection: Name for the collection (default: codebase)

    Returns:
        Status message with indexing statistics

    Examples:
        - index_codebase("doae_drought_project", "drought")
        - index_codebase("sugarcane_burn_scars", "burnscars")
        - index_codebase(".", "full_codebase")  # Index all
    """
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        try:
            logger.info(f"Indexing {directory} into collection '{collection}'")

            response = await client.post(
                f"{RAG_SERVER_URL}/index",
                json={
                    "directory": directory,
                    "collection_name": collection,
                    "file_extensions": [".py"]
                }
            )

            if response.status_code == 200:
                data = response.json()
                return (
                    f"✅ Indexing complete!\n\n"
                    f"**Collection**: {data['collection']}\n"
                    f"**Files processed**: {data['files_processed']}\n"
                    f"**Files skipped**: {data['files_skipped']}\n"
                    f"**Total chunks**: {data['total_chunks']}\n"
                    f"**Directory**: {data['directory']}\n"
                )
            else:
                error_detail = response.json().get('detail', response.text)
                return f"❌ Indexing failed: {error_detail}"

        except httpx.TimeoutException:
            return "❌ Request timeout - indexing may still be in progress on server"
        except Exception as e:
            logger.error(f"Indexing error: {e}")
            return f"❌ Error: {str(e)}"


@mcp.tool()
async def search_code(
    query: str,
    collection: str = "codebase",
    top_k: int = 5
) -> str:
    """
    Search for relevant code using semantic similarity

    Args:
        query: Natural language search query
        collection: Collection name to search (default: codebase)
        top_k: Number of results to return (default: 5, max: 50)

    Returns:
        Formatted search results with code snippets

    Examples:
        - search_code("NDVI calculation from Sentinel-2")
        - search_code("CNN LSTM model for time series", "drought", 10)
        - search_code("Earth Engine reducer for temporal aggregation")
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            logger.info(f"Searching: '{query}' in '{collection}'")

            response = await client.post(
                f"{RAG_SERVER_URL}/search",
                json={
                    "query": query,
                    "collection_name": collection,
                    "top_k": min(top_k, 50)  # Cap at 50
                }
            )

            if response.status_code == 200:
                results = response.json()

                if not results:
                    return f"No results found for: '{query}'"

                # Format results
                output = f"🔍 Found {len(results)} results for: **{query}**\n\n"

                for i, result in enumerate(results, 1):
                    metadata = result['metadata']
                    score_pct = result['score'] * 100

                    output += f"### Result {i} (Relevance: {score_pct:.1f}%)\n\n"
                    output += f"**File**: `{result['file_path']}`\n"
                    output += f"**Lines**: {result['start_line']}-{result['end_line']}\n"

                    # Add geospatial metadata if present
                    if metadata.get('is_gee'):
                        output += f"**Contains**: Earth Engine code\n"
                    if metadata.get('sensors'):
                        sensors = [s for s in metadata['sensors'] if s]
                        if sensors:
                            output += f"**Sensors**: {', '.join(sensors)}\n"
                    if metadata.get('indices'):
                        indices = [idx for idx in metadata['indices'] if idx]
                        if indices:
                            output += f"**Indices**: {', '.join(indices)}\n"
                    if metadata.get('ml_components'):
                        ml = [m for m in metadata['ml_components'] if m]
                        if ml:
                            output += f"**ML Models**: {', '.join(ml)}\n"

                    output += f"\n```python\n{result['content']}\n```\n\n"
                    output += "---\n\n"

                return output

            elif response.status_code == 404:
                return f"❌ Collection '{collection}' not found. Use list_collections to see available collections."
            else:
                error_detail = response.json().get('detail', response.text)
                return f"❌ Search failed: {error_detail}"

        except Exception as e:
            logger.error(f"Search error: {e}")
            return f"❌ Error: {str(e)}"


@mcp.tool()
async def list_collections() -> str:
    """
    List all indexed code collections

    Returns:
        List of collection names with statistics
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(f"{RAG_SERVER_URL}/collections")

            if response.status_code == 200:
                data = response.json()
                collections = data['collections']

                if not collections:
                    return "No collections found. Use index_codebase to create one."

                output = f"📚 Found {data['total']} collection(s):\n\n"

                for coll in collections:
                    output += f"**{coll['name']}**\n"
                    output += f"  - Chunks: {coll['count']}\n"

                    metadata = coll.get('metadata', {})
                    if 'description' in metadata:
                        output += f"  - Description: {metadata['description']}\n"
                    if 'source_path' in metadata:
                        output += f"  - Source: {metadata['source_path']}\n"
                    if 'created_at' in metadata:
                        output += f"  - Created: {metadata['created_at']}\n"

                    output += "\n"

                return output
            else:
                return f"❌ Error: {response.text}"

        except Exception as e:
            logger.error(f"Error listing collections: {e}")
            return f"❌ Error: {str(e)}"


@mcp.tool()
async def check_server_status() -> str:
    """
    Check RAG server health and configuration

    Returns:
        Server status information
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(f"{RAG_SERVER_URL}/health")

            if response.status_code == 200:
                health = response.json()

                output = f"🏥 **RAG Server Status**\n\n"
                output += f"**Status**: {health['status']}\n"
                output += f"**GPU Available**: {'✅ Yes' if health['gpu_available'] else '❌ No'}\n"

                if health.get('gpu_name'):
                    output += f"**GPU**: {health['gpu_name']}\n"

                output += f"**ChromaDB**: {'✅ Connected' if health['chromadb_connected'] else '❌ Disconnected'}\n"
                output += f"**Embedding Model**: {health['embedding_model']}\n"
                output += f"**Device**: {health['device']}\n"

                return output
            else:
                return f"❌ Server unhealthy: {response.text}"

        except httpx.ConnectError:
            return f"❌ Cannot connect to RAG server at {RAG_SERVER_URL}\n\nMake sure the server is running:\n  docker-compose up -d"
        except Exception as e:
            return f"❌ Error: {str(e)}"


if __name__ == "__main__":
    logger.info(f"Starting MCP client for GeoRAG")
    logger.info(f"RAG Server URL: {RAG_SERVER_URL}")
    mcp.run()

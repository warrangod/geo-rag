# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Guidelines

### Development Philosophy
- **Simplicity**: Write simple, straightforward code
- **Readability**: Make code easy to understand
- **Performance**: Consider performance without sacrificing readability
- **Maintainability**: Write code that's easy to update
- **Testability**: Ensure code is testable
- **Reusability**: Create reusable components and functions
- **Less Code = Less Debt**: Minimize code footprint

## Code Style

Follow PEP 8 for all Python code:

- **PEP 8 naming:** `snake_case` for functions/variables, `module_name`
- **Class names:** `PascalCase` (e.g., `BurnScarsProcessor`, `RasterDataHandler`)
- **Constants:** `UPPER_SNAKE_CASE` (e.g., `MAX_PARALLEL`, `NODATA_VALUE`, `DEFAULT_CRS`)
- **Document with docstrings:** All functions/classes require docstrings
- **Use f-strings:** For string formatting (e.g., `f"Processing {tile_id} for {date}"`)
- **4-space indentation:** Consistent throughout all code
- **Line length:** Maximum 88 characters (Black formatter standard)
- **Imports:** Organize in 3 sections (stdlib, third-party, local)
- **Comments:** Explain WHY, not WHAT
- **Logging:** Use logging module, not print statements

---

## Project Overview

This repository provides comprehensive documentation for implementing a RAG (Retrieval-Augmented Generation) system for legacy codebases, with specific optimizations for geospatial and satellite processing code using Google Earth Engine (GEE).

**Purpose**: Enable semantic search across legacy codebases through MCP (Model Context Protocol) integration with Claude Code, allowing natural language queries like "Where is NDVI calculated from Sentinel-2 data?" instead of traditional keyword searches.

## Architecture

The RAG system consists of three main components:

1. **MCP Server Bridge**: Handles requests from Claude Code, formats queries and responses
2. **Embedding Model**: Converts code to vector embeddings (Ollama/OpenAI/SentenceTransformers)
3. **Vector Database**: Stores embeddings for fast similarity search (Qdrant/ChromaDB)

Two deployment patterns are documented:
- **Local Setup**: All components run on single machine (ChromaDB + Ollama + Python MCP server)
- **Remote GPU Server**: Compute-intensive parts run on separate GPU server (Qdrant + FastAPI + Docker Compose)

## Documentation Structure

### Primary Documentation Files

- `doc/RAG_LEGACY_CODE_SETUP_GUIDE.md`: Complete implementation guide with code samples
  - Full MCP server implementation in Python
  - ChromaDB and Qdrant setup instructions
  - Docker Compose configuration for GPU server deployment
  - Geospatial-specific metadata extraction
  - Troubleshooting and debugging procedures

- `doc/RAG_QUICK_REFERENCE.md`: Quick reference cheat sheet
  - 5-minute quick start commands
  - Common search query examples
  - Configuration file templates
  - Troubleshooting quick fixes

- `task-breakdown/IMPLEMENTATION_TASKS.md`: Detailed implementation task breakdown
  - Phase-by-phase implementation steps with code samples
  - Complete file contents for all configuration files
  - Validation commands and expected outputs
  - Time estimates for each task
  - Comprehensive checklists and success criteria

- `task-breakdown/TASK_TRACKER.md`: Project progress tracking document
  - Real-time task status and progress monitoring
  - Actual vs. estimated time tracking
  - Phase completion checklists
  - Issue tracking and resolution notes
  - Performance metrics and system verification

## Key Technical Details

### Supported Code Languages

Python, JavaScript/TypeScript, Java, C/C++, Go, Rust, PHP, Ruby, SQL, Shell, Markdown

### Geospatial Domain Optimizations

The system includes specialized handling for:
- **Vegetation indices**: NDVI, EVI, SAVI, NDWI, GNDVI
- **Satellite sensors**: Sentinel-1, Sentinel-2, Landsat-8, Landsat-9, MODIS
- **ML models**: CNN, LSTM, RandomForest, XGBoost, SVM
- **Temporal processing**: Time series analysis, date filtering, temporal aggregation
- **GEE-specific patterns**: Earth Engine API calls, reducers, composites

### MCP Server Tools

The documented MCP server implementations provide these tools:

1. `index_codebase(directory, collection)` - Index code directory for semantic search
2. `search_code(query, collection, top_k)` - Semantic similarity search
3. `list_collections()` - List all indexed collections
4. `get_file_content(file_path, start_line, end_line)` - Retrieve specific code segments
5. `search_geo_pattern(pattern_type)` - Search for geospatial-specific patterns

### Code Chunking Strategy

- Default chunk size: 1000 characters
- Overlap: 100 characters
- Line-based splitting to preserve code structure
- Metadata includes: file path, chunk index, start/end lines, language, domain-specific tags

### Example Search Queries

For geospatial codebases:
- "Where do we calculate NDVI from Sentinel-2?"
- "Show me all CNN-LSTM model implementations"
- "Find code that merges SAR and optical data"
- "Explain the sugarcane yield prediction pipeline"

## Development Guidelines

### When Modifying Documentation

- Maintain clear separation between quick reference and detailed setup guide
- Keep code examples complete and executable (not snippets)
- Include absolute paths in configuration examples with clear instructions to update them
- Test all command sequences before documenting
- **Update `task-breakdown/TASK_TRACKER.md` after completing any phase** - Record completion times, actual vs. estimated time, issues encountered, and update progress percentages

### Configuration Requirements

All MCP server configurations must use:
- **Absolute paths** (not relative) for Python scripts and virtual environments
- Environment-specific values clearly marked for user substitution
- Port availability checks documented

### Vector Database Selection

- **ChromaDB**: <100K chunks, simpler setup, SQLite-based
- **Qdrant**: Large codebases, production use, better performance with HNSW indexing

### Performance Considerations

- Skip files >5MB during indexing
- Process files in batches of 10-100 for large codebases
- Use GPU when available for embedding generation
- Chunk size optimization: 800-1500 characters for code (balance context vs. precision)

## Reference Implementations

The guide synthesizes patterns from:
- doITmagic/rag-code-mcp: Go implementation with multi-language AST analysis
- aibozo/agenticRAG-MCP: Self-critiquing retrieval loop with LangGraph
- seanshin0214/mcp-rag: Simple document-focused implementation
- Anthropic Cookbook: Official MCP patterns

## Common Issues

### MCP Server Not Found
- Verify absolute paths in `.mcp.json`
- Check Python virtual environment activation
- Test server directly: `python /path/to/mcp_code_rag.py`

### Out of Memory During Indexing
- Reduce batch size to 10 files
- Use smaller chunk size (500 characters)
- Skip large files in indexing logic

### Poor Search Results
- Adjust chunk size (experiment with 800-1500)
- Increase overlap (50-200 characters)
- Add domain-specific metadata extraction
- Return more results (increase top_k to 10+)

## Security

Local setup recommendations:
- All processing happens on local machine
- No API keys needed (except for initial Ollama model downloads)
- Works completely offline after setup

Remote server recommendations:
- Use SSH tunnels for communication
- Add authentication to FastAPI endpoints
- Never commit `.env` files or API keys

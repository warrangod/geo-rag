#!/bin/bash
# Test network access to GeoRAG server

SERVER_IP="YOUR_SERVER_IP"
RAG_PORT="8001"
CHROMA_PORT="8000"

echo "Testing GeoRAG Network Access"
echo "==============================="
echo

# Test RAG API
echo "1. Testing RAG API (http://${SERVER_IP}:${RAG_PORT}/health)"
RAG_RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" http://${SERVER_IP}:${RAG_PORT}/health)
if [ "$RAG_RESPONSE" -eq 200 ]; then
  echo "   ✅ RAG API accessible"
  curl -s http://${SERVER_IP}:${RAG_PORT}/health | python3 -m json.tool 2>/dev/null || curl -s http://${SERVER_IP}:${RAG_PORT}/health
else
  echo "   ❌ RAG API not accessible (HTTP $RAG_RESPONSE)"
fi

echo

# Test ChromaDB
echo "2. Testing ChromaDB (http://${SERVER_IP}:${CHROMA_PORT}/api/v2/heartbeat)"
CHROMA_RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" http://${SERVER_IP}:${CHROMA_PORT}/api/v2/heartbeat)
if [ "$CHROMA_RESPONSE" -eq 200 ]; then
  echo "   ✅ ChromaDB accessible"
else
  echo "   ❌ ChromaDB not accessible (HTTP $CHROMA_RESPONSE)"
  echo "   Note: ChromaDB access not required for MCP client"
fi

echo

# Test collections
echo "3. Testing Collections Endpoint"
curl -s http://${SERVER_IP}:${RAG_PORT}/collections | python3 -m json.tool 2>/dev/null || curl -s http://${SERVER_IP}:${RAG_PORT}/collections

echo
echo "==============================="
echo "Network access test complete"

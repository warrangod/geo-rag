# Network Access Setup Guide

**Configure remote access to the GeoRAG server for multi-user deployment.**

---

## Server Information

**Primary Server IP**: `YOUR_SERVER_IP`
**Alternate IP**: `YOUR_SERVER_IP_ALT`
**Hostname**: Run `hostname` on server to verify

**Services**:
- ChromaDB: Port 8000 (HTTP API)
- RAG API: Port 8001 (FastAPI)

**Status**: Both services listening on `0.0.0.0` (all interfaces) ✅

---

## Quick Start

### On Server

```bash
# 1. Verify server IP
hostname -I

# 2. Check services are accessible
curl http://localhost:8001/health

# 3. Configure firewall (Ubuntu/Debian)
sudo ufw allow 8001/tcp
sudo ufw status

# Or for RHEL/CentOS
sudo firewall-cmd --permanent --add-port=8001/tcp
sudo firewall-cmd --reload
```

### On Client Machine

```bash
# Test connection from client
curl http://YOUR_SERVER_IP:8001/health

# Expected response:
# {"status":"healthy","chromadb_connected":true,...}
```

---

## Server Configuration

### 1. Verify Services Are Running

```bash
# Check Docker containers
docker-compose ps

# Verify services listen on all interfaces
ss -tlnp | grep -E ':(8000|8001)'

# Expected output:
# LISTEN 0.0.0.0:8001  (RAG API)
# LISTEN 0.0.0.0:8000  (ChromaDB)
```

### 2. Configure Firewall

#### Ubuntu/Debian (UFW)

```bash
# Check current status
sudo ufw status

# Allow RAG API port (8001)
sudo ufw allow 8001/tcp comment 'GeoRAG API'

# Optional: Allow ChromaDB port (8000) if needed for direct access
sudo ufw allow 8000/tcp comment 'ChromaDB API'

# Verify rules
sudo ufw status numbered
```

#### RHEL/CentOS/Fedora (firewalld)

```bash
# Check current zones
sudo firewall-cmd --get-active-zones

# Add RAG API port
sudo firewall-cmd --permanent --add-port=8001/tcp
sudo firewall-cmd --permanent --add-service=georag-api

# Optional: Add ChromaDB port
sudo firewall-cmd --permanent --add-port=8000/tcp

# Reload firewall
sudo firewall-cmd --reload

# Verify
sudo firewall-cmd --list-all
```

#### iptables (Manual)

```bash
# Allow RAG API port
sudo iptables -A INPUT -p tcp --dport 8001 -j ACCEPT

# Save rules (Ubuntu/Debian)
sudo iptables-save > /etc/iptables/rules.v4

# Save rules (RHEL/CentOS)
sudo service iptables save
```

### 3. Test Network Access

```bash
# From server itself
curl http://localhost:8001/health
curl http://127.0.0.1:8001/health

# From another machine on the network
curl http://YOUR_SERVER_IP:8001/health

# If blocked, check:
# - Firewall rules: sudo ufw status
# - SELinux: getenforce (should be Permissive or Disabled)
# - Network connectivity: ping YOUR_SERVER_IP
```

### 4. Security Considerations

**For internal network deployment**:
- ✅ Firewall configured to limit access
- ✅ Services listen on private IP (172.16.x.x)
- ⚠️  No authentication (add if needed - see Task 4.5)

**For production deployment**:
- ⚠️  Add authentication (HTTP Basic or API key)
- ⚠️  Use HTTPS/TLS with reverse proxy
- ⚠️  Implement rate limiting
- ⚠️  Add IP whitelist if possible

---

## Client Configuration

### Method 1: Update MCP Client (Recommended)

Each client machine needs to update `mcp_client.py` to point to the server IP.

#### On Each Client Machine

```bash
# 1. Navigate to project directory
cd /path/to/geo-rag

# 2. Edit mcp_client.py
nano mcp_client.py

# 3. Update RAG_SERVER_URL
# Change from:
RAG_SERVER_URL = "http://localhost:8001"

# To:
RAG_SERVER_URL = "http://YOUR_SERVER_IP:8001"

# 4. Test connection
source venv_mcp/bin/activate
python mcp_client.py
```

#### Create Client-Specific Config

Create `mcp_client_remote.py` for network access:

```python
#!/usr/bin/env python3
"""
MCP Client for GeoRAG - Remote Server Configuration
Connects to remote RAG server instead of localhost
"""

import asyncio
import httpx
from fastmcp import FastMCP

# Remote server configuration
RAG_SERVER_URL = "http://YOUR_SERVER_IP:8001"  # Update with your server IP
REQUEST_TIMEOUT = 30.0

# Rest of the file is identical to mcp_client.py
# ... (copy from mcp_client.py)
```

### Method 2: Environment Variable

```bash
# Set environment variable
export RAG_SERVER_URL="http://YOUR_SERVER_IP:8001"

# Update mcp_client.py to read from environment
import os
RAG_SERVER_URL = os.getenv("RAG_SERVER_URL", "http://localhost:8001")
```

### Method 3: Configuration File

Create `config/client_config.json`:

```json
{
  "rag_server": {
    "host": "YOUR_SERVER_IP",
    "port": 8001,
    "protocol": "http",
    "timeout": 30
  },
  "chromadb": {
    "host": "YOUR_SERVER_IP",
    "port": 8000,
    "protocol": "http"
  }
}
```

Update `mcp_client.py` to read from config:

```python
import json

with open("config/client_config.json") as f:
    config = json.load(f)

RAG_SERVER_URL = f"{config['rag_server']['protocol']}://{config['rag_server']['host']}:{config['rag_server']['port']}"
```

---

## Update Claude Code Configuration

Each client needs to update their `.mcp.json` configuration.

### Location of .mcp.json

**Linux**: `~/.config/claude-code/.mcp.json`
**macOS**: `~/Library/Application Support/Claude Code/.mcp.json`
**Windows**: `%APPDATA%\Claude Code\.mcp.json`

### Update Configuration

```json
{
  "mcpServers": {
    "geo-rag": {
      "command": "/path/to/venv_mcp/bin/python",
      "args": [
        "/path/to/geo-rag/mcp_client_remote.py"
      ],
      "env": {
        "RAG_SERVER_URL": "http://YOUR_SERVER_IP:8001"
      }
    }
  }
}
```

**Or use environment variable approach**:

```json
{
  "mcpServers": {
    "geo-rag": {
      "command": "/path/to/venv_mcp/bin/python",
      "args": ["/path/to/geo-rag/mcp_client.py"],
      "env": {
        "RAG_SERVER_URL": "http://YOUR_SERVER_IP:8001"
      }
    }
  }
}
```

---

## Testing Network Access

### Test Script

Create `scripts/test_network_access.sh`:

```bash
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
  curl -s http://${SERVER_IP}:${RAG_PORT}/health | jq '.'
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
curl -s http://${SERVER_IP}:${RAG_PORT}/collections | jq '.'

echo
echo "==============================="
echo "Network access test complete"
```

### Run Test from Client

```bash
# Make executable
chmod +x scripts/test_network_access.sh

# Run test
./scripts/test_network_access.sh

# Expected output:
# ✅ RAG API accessible
# ✅ ChromaDB accessible (optional)
# Collections list displayed
```

---

## Troubleshooting

### Issue: Connection Refused

```bash
# 1. Check if services are running
docker-compose ps

# 2. Check if ports are listening
ss -tlnp | grep -E ':(8000|8001)'

# 3. Restart services
docker-compose restart

# 4. Check Docker network
docker network ls
docker network inspect geo-rag_default
```

### Issue: Connection Timeout

```bash
# 1. Check firewall on server
sudo ufw status
sudo firewall-cmd --list-all

# 2. Test connectivity
ping YOUR_SERVER_IP

# 3. Check routing
traceroute YOUR_SERVER_IP

# 4. Verify no intermediate firewalls blocking ports
telnet YOUR_SERVER_IP 8001
```

### Issue: SELinux Blocking (RHEL/CentOS)

```bash
# Check SELinux status
getenforce

# Temporarily disable to test
sudo setenforce 0

# If that fixes it, add permanent rule
sudo semanage port -a -t http_port_t -p tcp 8001
sudo setenforce 1
```

### Issue: Docker Not Binding to Network Interface

```bash
# Check docker-compose.yml ports configuration
# Should be: "8001:8001" (binds to all interfaces)
# Not: "127.0.0.1:8001:8001" (binds to localhost only)

# Edit docker-compose.yml if needed
ports:
  - "0.0.0.0:8001:8001"  # Explicit bind to all interfaces

# Restart
docker-compose down
docker-compose up -d
```

---

## Multi-Site Deployment

For organizations with multiple locations or offices:

### VPN Access

```bash
# Server behind VPN
# Clients connect via VPN and use internal IP
RAG_SERVER_URL="http://YOUR_SERVER_IP:8001"

# Advantages:
# - Secure encrypted connection
# - No public exposure
# - Existing VPN infrastructure
```

### SSH Tunnel

```bash
# On client machine
ssh -L 8001:localhost:8001 user@YOUR_SERVER_IP

# Use localhost in client config
RAG_SERVER_URL="http://localhost:8001"

# Advantages:
# - Encrypted connection
# - No firewall changes needed
# - Works from anywhere with SSH access
```

### Reverse Proxy (Nginx/Apache)

```nginx
# /etc/nginx/sites-available/georag
server {
    listen 80;
    server_name georag.example.com;

    location / {
        proxy_pass http://localhost:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}

# Enable HTTPS with Let's Encrypt
# certbot --nginx -d georag.example.com
```

---

## Security Hardening

**For production deployment**, see Task 4.5 for authentication setup.

### Recommended Security Measures

1. **Add Authentication**
   - HTTP Basic Auth (simple)
   - API Key validation (better)
   - JWT tokens (best)

2. **Use HTTPS/TLS**
   - Nginx reverse proxy with SSL
   - Let's Encrypt certificates
   - Force HTTPS redirect

3. **IP Whitelisting**
   ```bash
   # UFW: Allow only specific IPs
   sudo ufw allow from 172.16.99.0/24 to any port 8001
   ```

4. **Rate Limiting**
   ```nginx
   # Nginx rate limiting
   limit_req_zone $binary_remote_addr zone=georag:10m rate=10r/s;
   ```

5. **Monitoring & Alerts**
   - Log all access
   - Alert on failed auth attempts
   - Monitor for unusual traffic patterns

---

## Client Machine Setup Checklist

For each client machine:

- [ ] Install Python 3.9+
- [ ] Create virtual environment: `python3 -m venv venv_mcp`
- [ ] Install dependencies: `pip install fastmcp httpx`
- [ ] Copy `mcp_client.py` (or create `mcp_client_remote.py`)
- [ ] Update `RAG_SERVER_URL` to server IP
- [ ] Test connection: `curl http://YOUR_SERVER_IP:8001/health`
- [ ] Update `.mcp.json` for Claude Code
- [ ] Restart Claude Code
- [ ] Verify MCP tools available: `mcp__geo-rag__check_server_status()`

---

## Reference

**Server**: YOUR_SERVER_IP:8001
**Primary IP**: YOUR_SERVER_IP
**Alternate IP**: YOUR_SERVER_IP_ALT
**RAG API**: Port 8001
**ChromaDB**: Port 8000

**Firewall Status**: Needs configuration (see steps above)
**Authentication**: Not configured (optional - see Task 4.5)
**HTTPS**: Not configured (recommended for production)

---

**Last Updated**: 2025-11-30 | **Version**: 1.0

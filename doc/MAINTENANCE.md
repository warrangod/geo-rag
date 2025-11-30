# GeoRAG Maintenance Guide

**System maintenance, backups, monitoring, and scaling procedures for the GeoRAG semantic code search system.**

---

## Table of Contents

- [Quick Maintenance Checklist](#quick-maintenance-checklist)
- [Re-indexing Collections](#re-indexing-collections)
- [Backup Procedures](#backup-procedures)
- [Monitoring](#monitoring)
- [Log Management](#log-management)
- [Database Maintenance](#database-maintenance)
- [Performance Optimization](#performance-optimization)
- [Scaling Considerations](#scaling-considerations)
- [Disaster Recovery](#disaster-recovery)

---

## Quick Maintenance Checklist

### Daily
- [ ] Check service health
- [ ] Monitor disk usage
- [ ] Review error logs (if any issues reported)

### Weekly
- [ ] Review full logs for warnings
- [ ] Check ChromaDB database size
- [ ] Verify backup integrity

### Monthly
- [ ] Backup ChromaDB data
- [ ] Review and clean unused collections
- [ ] Update dependencies (if needed)

### After Code Changes
- [ ] Re-index affected collections
- [ ] Verify search quality
- [ ] Update documentation

---

## Re-indexing Collections

### When to Re-index

Re-indexing is necessary when:

1. **Code changes** - Functions/classes added, modified, or removed
2. **Bug fixes** - Important logic corrections
3. **Refactoring** - Structure or naming changes
4. **Poor search results** - Collection data is stale
5. **Chunking strategy changes** - After updating chunking logic in `rag_server.py`

### Re-index Single Collection

```bash
# Method 1: Delete and re-create (recommended)
curl -X DELETE http://localhost:8001/collection/drought

curl -X POST http://localhost:8001/index \
  -H "Content-Type: application/json" \
  -d '{
    "directory": "/code/doae_drought_project",
    "collection": "drought"
  }'

# Method 2: Via MCP tools in Claude Code
mcp__geo-rag__index_codebase(
    "/code/doae_drought_project",
    "drought"
)
```

### Re-index All Collections

```bash
#!/bin/bash
# re-index-all.sh

# Configuration
COLLECTIONS=(
  "drought:/code/doae_drought_project:/code/drought_disaster:/code/model_drought_v2:/code/model_drought_v3"
  "burnscars:/code/burnscars_models:/code/hotspot_burn_areas"
  "sugarcane:/code/sugarcane_burn_scars:/code/sugarcane_classification"
  "foresttype:/code/model_foresttype:/code/model_foresttype_v2"
  "carbon_credit:/code/model_carbon_credit_rf_v1:/code/model_carbon_credit_sagemaker"
)

for entry in "${COLLECTIONS[@]}"; do
  IFS=':' read -r collection dirs <<< "$entry"

  echo "Re-indexing collection: $collection"

  # Delete old collection
  curl -X DELETE http://localhost:8001/collection/$collection

  # Index each directory for this collection
  for dir in ${dirs//:/ }; do
    echo "  Indexing: $dir"
    curl -X POST http://localhost:8001/index \
      -H "Content-Type: application/json" \
      -d "{
        \"directory\": \"$dir\",
        \"collection\": \"$collection\"
      }"
  done

  echo "Collection $collection re-indexed successfully"
  echo "---"
done

echo "All collections re-indexed!"
```

### Verify Re-indexing

```bash
# Check collection counts
curl http://localhost:8001/collections

# Test search in re-indexed collection
curl -X POST http://localhost:8001/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "NDVI calculation",
    "collection": "drought",
    "top_k": 3
  }'
```

### Incremental Indexing (Future Enhancement)

Current implementation: **Full re-index** (deletes old, creates new)

Future improvement:
- Track file modification times
- Only re-index changed files
- Merge with existing embeddings
- Significantly faster updates

**Status**: Not yet implemented (see Future Improvements section)

---

## Backup Procedures

### What to Backup

1. **ChromaDB data** - Vector embeddings and metadata
2. **Configuration files** - `.env`, `docker-compose.yml`, MCP configs
3. **Code** - Version controlled (Git)

### ChromaDB Backup

#### Manual Backup

```bash
# Stop services to ensure data consistency
docker-compose stop

# Backup ChromaDB data directory
BACKUP_DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backup/georag/chromadb_${BACKUP_DATE}"

# Create backup
mkdir -p "$BACKUP_DIR"
cp -r data/chroma_data/* "$BACKUP_DIR/"

# Verify backup size
du -sh "$BACKUP_DIR"

# Restart services
docker-compose up -d

echo "Backup completed: $BACKUP_DIR"
```

#### Automated Backup Script

```bash
#!/bin/bash
# backup-chromadb.sh

# Configuration
BACKUP_ROOT="/backup/georag"
RETENTION_DAYS=30
PROJECT_DIR="/fs1/tor_project/geo-rag"

# Create backup directory
BACKUP_DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="${BACKUP_ROOT}/chromadb_${BACKUP_DATE}"
mkdir -p "$BACKUP_DIR"

# Log file
LOG_FILE="${BACKUP_ROOT}/backup.log"

echo "[$(date)] Starting ChromaDB backup..." | tee -a "$LOG_FILE"

# Stop services
cd "$PROJECT_DIR"
docker-compose stop chromadb

# Copy data
cp -r data/chroma_data/* "$BACKUP_DIR/"

# Restart services
docker-compose up -d chromadb

# Verify backup
BACKUP_SIZE=$(du -sh "$BACKUP_DIR" | cut -f1)
echo "[$(date)] Backup completed: $BACKUP_DIR ($BACKUP_SIZE)" | tee -a "$LOG_FILE"

# Clean old backups (keep last 30 days)
find "$BACKUP_ROOT" -name "chromadb_*" -type d -mtime +$RETENTION_DAYS -exec rm -rf {} \;

echo "[$(date)] Old backups cleaned (retention: ${RETENTION_DAYS} days)" | tee -a "$LOG_FILE"
```

#### Schedule Automated Backups (Cron)

```bash
# Edit crontab
crontab -e

# Add backup schedule (daily at 2 AM)
0 2 * * * /fs1/tor_project/geo-rag/scripts/backup-chromadb.sh

# Weekly backup (Sundays at 3 AM)
0 3 * * 0 /fs1/tor_project/geo-rag/scripts/backup-chromadb.sh
```

### Configuration Backup

```bash
# Backup all configuration files
BACKUP_DATE=$(date +%Y%m%d)
CONFIG_BACKUP="/backup/georag/config_${BACKUP_DATE}.tar.gz"

tar -czf "$CONFIG_BACKUP" \
  .env \
  docker-compose.yml \
  mcp_client.py \
  .mcp.json.example \
  requirements.txt

echo "Configuration backed up: $CONFIG_BACKUP"
```

### Restore from Backup

```bash
# Stop services
docker-compose stop

# Restore ChromaDB data
RESTORE_DIR="/backup/georag/chromadb_20251130_020000"
rm -rf data/chroma_data/*
cp -r "$RESTORE_DIR"/* data/chroma_data/

# Verify permissions
chmod -R 755 data/chroma_data/

# Restart services
docker-compose up -d

# Verify collections
curl http://localhost:8001/collections
```

---

## Monitoring

### Service Health Monitoring

#### Health Check Script

```bash
#!/bin/bash
# health-check.sh

# Configuration
API_URL="http://localhost:8001/health"
CHROMA_URL="http://localhost:8000/api/v2/heartbeat"
LOG_FILE="/fs1/tor_project/geo-rag/logs/health.log"

# Check RAG API
RAG_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$API_URL")
if [ "$RAG_STATUS" -eq 200 ]; then
  echo "[$(date)] RAG API: OK" >> "$LOG_FILE"
else
  echo "[$(date)] RAG API: FAILED (HTTP $RAG_STATUS)" >> "$LOG_FILE"
  # Send alert (email, Slack, etc.)
fi

# Check ChromaDB
CHROMA_STATUS=$(curl -s -o /dev/null -w "%{http_code}" "$CHROMA_URL")
if [ "$CHROMA_STATUS" -eq 200 ]; then
  echo "[$(date)] ChromaDB: OK" >> "$LOG_FILE"
else
  echo "[$(date)] ChromaDB: FAILED (HTTP $CHROMA_STATUS)" >> "$LOG_FILE"
  # Send alert
fi

# Check disk usage
DISK_USAGE=$(df -h /fs1 | awk 'NR==2 {print $5}' | sed 's/%//')
if [ "$DISK_USAGE" -gt 80 ]; then
  echo "[$(date)] WARNING: Disk usage at ${DISK_USAGE}%" >> "$LOG_FILE"
  # Send alert
fi
```

#### Schedule Health Checks

```bash
# Edit crontab
crontab -e

# Run health check every 15 minutes
*/15 * * * * /fs1/tor_project/geo-rag/scripts/health-check.sh
```

### Performance Monitoring

```bash
# Docker container stats
docker stats --no-stream geo-rag-rag_api-1 geo-rag-chromadb-1

# Expected output:
# CONTAINER           CPU %   MEM USAGE / LIMIT     MEM %   NET I/O
# geo-rag-rag_api-1   2%      500MB / 16GB          3%      1.2kB / 850B
# geo-rag-chromadb-1  1%      300MB / 16GB          2%      850B / 1.2kB
```

### Database Size Monitoring

```bash
# Check ChromaDB data size
du -sh data/chroma_data/

# Monitor growth over time
echo "$(date +%Y-%m-%d) $(du -sh data/chroma_data/ | cut -f1)" >> logs/db_size.log

# View growth trend
tail -20 logs/db_size.log
```

### Alert Thresholds

**Recommended thresholds**:
- **Disk usage**: Alert at >80%, Critical at >90%
- **Memory usage**: Alert at >12GB (out of 16GB)
- **CPU usage**: Alert if sustained >80% for 10+ minutes
- **API response time**: Alert if >1s for health checks
- **Database size**: Alert if growth >10GB/month

---

## Log Management

### View Logs

```bash
# View all service logs
docker-compose logs

# View specific service
docker-compose logs rag_api
docker-compose logs chromadb

# Follow logs in real-time
docker-compose logs -f

# Last 100 lines
docker-compose logs --tail=100

# Logs since timestamp
docker-compose logs --since 2025-11-30T00:00:00
```

### Log Rotation

#### Configure Docker Log Rotation

Edit `docker-compose.yml`:

```yaml
services:
  rag_api:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"

  chromadb:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

#### Manual Log Cleanup

```bash
# Find Docker log files
docker inspect geo-rag-rag_api-1 | grep LogPath

# Clean old logs (if needed)
docker-compose down
rm -f /var/lib/docker/containers/*/.*-json.log
docker-compose up -d
```

### Export Logs for Analysis

```bash
# Export last 7 days of logs
docker-compose logs --since 7d > logs/georag_$(date +%Y%m%d).log

# Analyze for errors
grep -i "error\|exception\|failed" logs/georag_$(date +%Y%m%d).log

# Count warning/error levels
grep -c "ERROR" logs/georag_$(date +%Y%m%d).log
grep -c "WARNING" logs/georag_$(date +%Y%m%d).log
```

---

## Database Maintenance

### ChromaDB Optimization

#### Vacuum Database (Reclaim Space)

ChromaDB uses SQLite for metadata. To reclaim space:

```bash
# Stop services
docker-compose stop

# Enter ChromaDB container
docker run --rm -v $(pwd)/data/chroma_data:/data \
  -it alpine sh

# Inside container: optimize SQLite database
apk add sqlite
cd /data
sqlite3 chroma.sqlite3 "VACUUM;"
exit

# Restart services
docker-compose up -d
```

#### Collection Cleanup

```bash
# List all collections with counts
curl http://localhost:8001/collections

# Delete unused collections
curl -X DELETE http://localhost:8001/collection/test_ast_final
curl -X DELETE http://localhost:8001/collection/old_collection
```

### Index Optimization

ChromaDB uses HNSW index for vector search. Optimization is automatic, but you can monitor:

```bash
# Check collection statistics
curl http://localhost:8001/collections

# Expected response per collection:
{
  "name": "drought",
  "count": 1300,          # Number of vectors
  "metadata": {...},      # Collection metadata
  "dimension": 384        # Embedding dimension
}
```

---

## Performance Optimization

### Indexing Performance

#### Batch Size Tuning

Edit `rag_server.py`:

```python
# Current default
BATCH_SIZE = 10  # Files processed per batch

# For faster indexing on high-memory systems
BATCH_SIZE = 50

# For lower memory usage
BATCH_SIZE = 5
```

#### Parallel Processing (Future Enhancement)

```python
# Current: Sequential file processing
# Future: Parallel processing with multiprocessing

from multiprocessing import Pool

def index_files_parallel(files, batch_size=10):
    with Pool(processes=4) as pool:
        pool.map(process_file, files)
```

### Search Performance

#### Embedding Model Optimization

```bash
# Current model: all-MiniLM-L6-v2 (fast, good quality)
# Alternative: all-mpnet-base-v2 (slower, better quality)

# Update .env
EMBEDDING_MODEL=sentence-transformers/all-mpnet-base-v2

# Restart services
docker-compose restart
```

#### Result Limit Optimization

```bash
# Default top_k=5 is optimal for most queries
# Reduce for faster searches
top_k=3

# Increase only when needed
top_k=10  # Comprehensive search
```

### GPU Acceleration

```bash
# Check GPU availability
docker exec -it geo-rag-rag_api-1 nvidia-smi

# Expected output:
# +-----------------------------------------------------------------------------+
# | NVIDIA-SMI 525.xx.xx    Driver Version: 525.xx.xx    CUDA Version: 12.x   |
# |-------------------------------+----------------------+----------------------+
# | GPU  Name        Persistence-M| Bus-Id        Disp.A | Volatile Uncorr. ECC |
# | ...
```

If GPU is not detected:

```bash
# Verify Docker GPU runtime
docker run --rm --gpus all nvidia/cuda:12.0-base nvidia-smi

# Rebuild with GPU support
docker-compose build --no-cache
docker-compose up -d
```

---

## Scaling Considerations

### Vertical Scaling (Single Server)

**Current setup**: Single Docker Compose deployment

**Scaling up**:
1. **Increase memory** - 16GB → 32GB+ for large codebases
2. **Add GPU** - NVIDIA GPU for faster embedding generation
3. **Faster storage** - SSD/NVMe for ChromaDB data
4. **More CPU cores** - Enable parallel processing

**Limits**:
- Single server: Up to ~1M code chunks
- ChromaDB: Designed for <10M vectors
- Above limits: Migrate to Qdrant (see Horizontal Scaling)

### Horizontal Scaling (Distributed)

**For large deployments** (>100 projects, >1M chunks):

1. **Migrate to Qdrant**
   - Better performance at scale
   - Horizontal scaling support
   - Advanced indexing options

2. **Load balancer**
   - Multiple RAG API instances
   - Nginx or HAProxy

3. **Separate embedding service**
   - Dedicated GPU server for embeddings
   - RAG API calls embedding service via HTTP

**Architecture**:
```
                ┌──────────────┐
                │ Load Balancer│
                └───────┬──────┘
                        │
         ┌──────────────┼──────────────┐
         ▼              ▼              ▼
    ┌────────┐    ┌────────┐    ┌────────┐
    │RAG API │    │RAG API │    │RAG API │
    └────┬───┘    └────┬───┘    └────┬───┘
         │             │             │
         └─────────────┼─────────────┘
                       ▼
               ┌───────────────┐
               │    Qdrant     │
               │   Cluster     │
               └───────────────┘
```

### Network Deployment

**For multi-user access**:

1. **Configure network access** (Task 4.1)
   - Open firewall port 8001
   - Update MCP client configs with server IP

2. **Add authentication** (Task 4.5)
   - HTTP Basic Auth
   - API key validation
   - Rate limiting

3. **Use HTTPS/TLS**
   - Nginx reverse proxy
   - SSL certificates
   - Secure communication

---

## Disaster Recovery

### Recovery Scenarios

#### Scenario 1: ChromaDB Data Corruption

```bash
# Stop services
docker-compose stop

# Restore from backup
rm -rf data/chroma_data/*
cp -r /backup/georag/chromadb_LATEST/* data/chroma_data/

# Restart
docker-compose up -d

# Verify
curl http://localhost:8001/collections
```

#### Scenario 2: Complete System Failure

```bash
# 1. Reinstall Docker
# 2. Clone repository
git clone <repo-url> geo-rag
cd geo-rag

# 3. Restore configuration
tar -xzf /backup/georag/config_LATEST.tar.gz

# 4. Restore ChromaDB data
cp -r /backup/georag/chromadb_LATEST/* data/chroma_data/

# 5. Start services
docker-compose build
docker-compose up -d

# 6. Verify
curl http://localhost:8001/health
curl http://localhost:8001/collections
```

#### Scenario 3: Lost All Backups (Full Re-index)

```bash
# Start services
docker-compose up -d

# Re-index all collections (use re-index-all.sh script)
bash scripts/re-index-all.sh

# Time estimate: ~20-30 minutes for current codebase
```

### Recovery Time Objectives

- **RTO (Recovery Time Objective)**: 30 minutes
- **RPO (Recovery Point Objective)**: 24 hours (daily backups)

---

## Troubleshooting Maintenance Issues

### Issue: Backup Too Large

**Symptom**: ChromaDB backup is >10GB

**Solutions**:
```bash
# 1. Check for unused collections
curl http://localhost:8001/collections

# 2. Delete old test collections
curl -X DELETE http://localhost:8001/collection/test_ast_final

# 3. Vacuum database to reclaim space
# (See Database Maintenance section)
```

### Issue: Slow Re-indexing

**Symptom**: Re-indexing takes hours instead of minutes

**Solutions**:
```bash
# 1. Check excluded directories
# Verify EXCLUDE_DIRS in rag_server.py includes:
# venv, site-packages, node_modules, etc.

# 2. Reduce batch size
# Edit rag_server.py: BATCH_SIZE = 5

# 3. Enable GPU (if available)
# Check .env: DEVICE=cuda

# 4. Index smaller chunks
# Edit .env: CHUNK_SIZE=500 (from 1000)
```

### Issue: Out of Disk Space

**Symptom**: Services fail, disk usage at 100%

**Solutions**:
```bash
# 1. Check disk usage
df -h

# 2. Clean Docker logs
docker-compose down
docker system prune -a

# 3. Delete old backups
find /backup/georag -mtime +30 -delete

# 4. Clean unused collections
curl -X DELETE http://localhost:8001/collection/OLD_COLLECTION

# 5. Vacuum ChromaDB (reclaim space)
```

---

## Best Practices Summary

### DO:
- ✅ Backup ChromaDB data regularly (weekly minimum)
- ✅ Monitor service health daily
- ✅ Re-index collections after significant code changes
- ✅ Review logs weekly for warnings/errors
- ✅ Test backup restores periodically
- ✅ Document configuration changes
- ✅ Keep retention policy for backups (30 days recommended)

### DON'T:
- ❌ Run backups during heavy usage (backup during off-hours)
- ❌ Delete data directories without backup
- ❌ Ignore disk space warnings
- ❌ Skip testing after re-indexing
- ❌ Store backups on same disk as data
- ❌ Commit `.env` files to Git

---

## Future Improvements

**Planned enhancements**:

1. **Incremental indexing** - Only re-index changed files
2. **Web UI** - Visual dashboard for monitoring and management
3. **Automated testing** - Health checks after re-indexing
4. **Metrics dashboard** - Grafana/Prometheus integration
5. **Migration to Qdrant** - Better scaling for large codebases
6. **Distributed deployment** - Multi-server setup documentation

---

## Support Resources

- **Setup Guide**: `doc/RAG_LEGACY_CODE_SETUP_GUIDE.md`
- **Usage Guide**: `doc/USAGE.md`
- **Task Tracker**: `task-breakdown/TASK_TRACKER.md`
- **Quick Reference**: `doc/RAG_QUICK_REFERENCE.md`

---

**Last Updated**: 2025-11-30 | **Version**: 1.0

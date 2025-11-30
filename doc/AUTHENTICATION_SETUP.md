# Authentication Setup Guide (Optional)

**Add HTTP Basic Authentication or API Key authentication to secure the GeoRAG API.**

---

## Should You Add Authentication?

### ✅ Add Authentication If:
- Deploying on public network or internet
- Multiple organizations accessing server
- Compliance requirements (GDPR, HIPAA, etc.)
- Need audit trail of who accessed what
- Production deployment

### ⏸️ Skip Authentication If:
- Running on private internal network only
- All users are trusted team members
- Development/testing environment
- Firewall already restricts access
- Planning to add later in production hardening

**Current Setup**: Internal network (172.16.x.x), can defer for MVP

---

## Option 1: HTTP Basic Authentication (Simple)

### Implementation

#### Update rag_server.py

Add authentication middleware:

```python
# At the top of rag_server.py
import secrets
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

# Initialize security
security = HTTPBasic()

# Add after app initialization
API_USERNAME = os.getenv("API_USERNAME", "admin")
API_PASSWORD = os.getenv("API_PASSWORD", "changeme")

def verify_credentials(credentials: HTTPBasicCredentials = Depends(security)):
    """Verify HTTP Basic Auth credentials"""
    correct_username = secrets.compare_digest(credentials.username, API_USERNAME)
    correct_password = secrets.compare_digest(credentials.password, API_PASSWORD)

    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username

# Add dependency to protected endpoints
@app.post("/index")
async def index_codebase(
    request: IndexRequest,
    background_tasks: BackgroundTasks,
    username: str = Depends(verify_credentials)  # Add this
):
    # ... existing code ...

@app.post("/search")
async def search_code(
    request: SearchRequest,
    username: str = Depends(verify_credentials)  # Add this
):
    # ... existing code ...

# Keep /health endpoint public (no auth)
```

#### Update .env

```bash
# Add to .env
API_USERNAME=georag_user
API_PASSWORD=secure_password_here_change_me
```

#### Update docker-compose.yml

```yaml
services:
  rag_api:
    environment:
      - API_USERNAME=${API_USERNAME}
      - API_PASSWORD=${API_PASSWORD}
```

#### Restart Services

```bash
# Rebuild and restart
docker-compose down
docker-compose build
docker-compose up -d
```

### Client Configuration

#### Update MCP Client

Modify `mcp_client.py`:

```python
import httpx
from httpx import BasicAuth

# Add credentials
API_USERNAME = os.getenv("API_USERNAME", "georag_user")
API_PASSWORD = os.getenv("API_PASSWORD", "secure_password_here")

# Update all httpx.AsyncClient calls
async with httpx.AsyncClient(
    timeout=REQUEST_TIMEOUT,
    auth=BasicAuth(API_USERNAME, API_PASSWORD)  # Add this
) as client:
    # ... rest of code
```

#### Update Client .env

```bash
# Client machine .env
RAG_SERVER_URL=http://YOUR_SERVER_IP:8001
API_USERNAME=georag_user
API_PASSWORD=secure_password_here
```

#### Update Claude Code Configuration

```json
{
  "mcpServers": {
    "geo-rag": {
      "command": "/path/to/venv_mcp/bin/python",
      "args": ["/path/to/mcp_client.py"],
      "env": {
        "RAG_SERVER_URL": "http://YOUR_SERVER_IP:8001",
        "API_USERNAME": "georag_user",
        "API_PASSWORD": "secure_password_here"
      }
    }
  }
}
```

### Testing

```bash
# Test without credentials (should fail)
curl http://YOUR_SERVER_IP:8001/search \
  -H "Content-Type: application/json" \
  -d '{"query": "test"}'
# Expected: 401 Unauthorized

# Test with credentials (should succeed)
curl -u georag_user:secure_password_here \
  http://YOUR_SERVER_IP:8001/search \
  -H "Content-Type: application/json" \
  -d '{"query": "test", "top_k": 1}'
# Expected: Search results
```

---

## Option 2: API Key Authentication (Better)

### Implementation

#### Update rag_server.py

```python
from fastapi import Security, HTTPException, status
from fastapi.security.api_key import APIKeyHeader

# API Key configuration
API_KEY_NAME = "X-API-Key"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

# Load valid API keys from environment
VALID_API_KEYS = set(os.getenv("API_KEYS", "").split(","))

async def verify_api_key(api_key: str = Security(api_key_header)):
    """Verify API key from header"""
    if not api_key or api_key not in VALID_API_KEYS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return api_key

# Add dependency to protected endpoints
@app.post("/index")
async def index_codebase(
    request: IndexRequest,
    background_tasks: BackgroundTasks,
    api_key: str = Depends(verify_api_key)  # Add this
):
    # ... existing code ...

@app.post("/search")
async def search_code(
    request: SearchRequest,
    api_key: str = Depends(verify_api_key)  # Add this
):
    # ... existing code ...
```

#### Generate API Keys

```bash
# Generate random API keys
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
# Example output: Kz8x9Y2p_vQ1rT3mN4sL7wE6uA5hJ8bC9dF0gH1iK2jM3n

# Generate multiple keys for different clients
python3 -c "import secrets; [print(secrets.token_urlsafe(32)) for _ in range(3)]"
```

#### Update .env

```bash
# Add to .env (comma-separated list)
API_KEYS=Kz8x9Y2p_vQ1rT3mN4sL7wE6uA5hJ8bC9dF0gH1iK2jM3n,aBcDeFgHiJkLmNoPqRsTuVwXyZ0123456789AbCdEf,xYz123AbC456DeF789GhI012JkL345MnO678PqR901

# Or use separate environment variables
API_KEY_CLIENT1=Kz8x9Y2p_vQ1rT3mN4sL7wE6uA5hJ8bC9dF0gH1iK2jM3n
API_KEY_CLIENT2=aBcDeFgHiJkLmNoPqRsTuVwXyZ0123456789AbCdEf
API_KEYS=${API_KEY_CLIENT1},${API_KEY_CLIENT2}
```

### Client Configuration

#### Update MCP Client

```python
# Add API key
API_KEY = os.getenv("API_KEY", "your_api_key_here")

# Update all httpx.AsyncClient calls
async with httpx.AsyncClient(
    timeout=REQUEST_TIMEOUT,
    headers={"X-API-Key": API_KEY}  # Add this
) as client:
    # ... rest of code
```

#### Update Client .env

```bash
# Client machine .env
RAG_SERVER_URL=http://YOUR_SERVER_IP:8001
API_KEY=Kz8x9Y2p_vQ1rT3mN4sL7wE6uA5hJ8bC9dF0gH1iK2jM3n
```

#### Update Claude Code Configuration

```json
{
  "mcpServers": {
    "geo-rag": {
      "env": {
        "RAG_SERVER_URL": "http://YOUR_SERVER_IP:8001",
        "API_KEY": "Kz8x9Y2p_vQ1rT3mN4sL7wE6uA5hJ8bC9dF0gH1iK2jM3n"
      }
    }
  }
}
```

### Testing

```bash
# Test without API key (should fail)
curl http://YOUR_SERVER_IP:8001/search \
  -H "Content-Type: application/json" \
  -d '{"query": "test"}'
# Expected: 401 Unauthorized

# Test with API key (should succeed)
curl http://YOUR_SERVER_IP:8001/search \
  -H "Content-Type: application/json" \
  -H "X-API-Key: Kz8x9Y2p_vQ1rT3mN4sL7wE6uA5hJ8bC9dF0gH1iK2jM3n" \
  -d '{"query": "test", "top_k": 1}'
# Expected: Search results
```

---

## Option 3: JWT Tokens (Advanced)

For production environments with many users:

### Features
- Time-limited tokens
- User roles and permissions
- Token refresh mechanism
- Revocation support

### Implementation

```python
from datetime import datetime, timedelta
from typing import Optional
import jwt
from passlib.context import CryptContext

# Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", secrets.token_urlsafe(32))
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# Add login endpoint
@app.post("/token")
async def login(username: str, password: str):
    # Verify credentials (check against database)
    if not verify_user(username, password):
        raise HTTPException(status_code=400, detail="Incorrect credentials")

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}
```

**Note**: JWT implementation requires additional packages:
```bash
pip install python-jose[cryptography] passlib[bcrypt]
```

---

## Security Best Practices

### Password/Key Management

1. **Never hardcode credentials**
   - ✅ Use environment variables
   - ✅ Use `.env` files (gitignored)
   - ❌ Never commit to Git

2. **Strong passwords/keys**
   ```bash
   # Generate strong password
   openssl rand -base64 32

   # Generate API key
   python3 -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

3. **Rotate credentials regularly**
   - Change passwords every 90 days
   - Rotate API keys quarterly
   - Update all clients after rotation

4. **Store securely**
   - Use password manager
   - Encrypt .env files
   - Limit file permissions: `chmod 600 .env`

### Rate Limiting

Add rate limiting to prevent abuse:

```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.post("/search")
@limiter.limit("10/minute")  # 10 requests per minute
async def search_code(
    request: Request,
    search_request: SearchRequest,
    api_key: str = Depends(verify_api_key)
):
    # ... existing code ...
```

Install dependency:
```bash
pip install slowapi
```

### HTTPS/TLS

For production, use HTTPS instead of HTTP:

#### Option A: Nginx Reverse Proxy

```nginx
server {
    listen 443 ssl;
    server_name georag.example.com;

    ssl_certificate /etc/letsencrypt/live/georag.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/georag.example.com/privkey.pem;

    location / {
        proxy_pass http://localhost:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

#### Option B: Traefik (Docker-native)

Update `docker-compose.yml`:

```yaml
services:
  traefik:
    image: traefik:v2.9
    command:
      - "--providers.docker=true"
      - "--entrypoints.websecure.address=:443"
      - "--certificatesresolvers.letsencrypt.acme.tlschallenge=true"
      - "--certificatesresolvers.letsencrypt.acme.email=admin@example.com"
      - "--certificatesresolvers.letsencrypt.acme.storage=/letsencrypt/acme.json"
    ports:
      - "443:443"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ./letsencrypt:/letsencrypt

  rag_api:
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.georag.rule=Host(`georag.example.com`)"
      - "traefik.http.routers.georag.entrypoints=websecure"
      - "traefik.http.routers.georag.tls.certresolver=letsencrypt"
```

---

## Monitoring & Auditing

### Log All Access

```python
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/access.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# Add to endpoints
@app.post("/search")
async def search_code(
    request: SearchRequest,
    api_key: str = Depends(verify_api_key)
):
    # Log access
    logger.info(f"Search query: {request.query} | API Key: {api_key[:8]}... | Results: {request.top_k}")

    # ... existing code ...
```

### Failed Authentication Alerts

```python
MAX_FAILED_ATTEMPTS = 5
failed_attempts = {}

async def verify_api_key(api_key: str = Security(api_key_header)):
    if not api_key or api_key not in VALID_API_KEYS:
        # Track failed attempts
        ip = request.client.host
        failed_attempts[ip] = failed_attempts.get(ip, 0) + 1

        if failed_attempts[ip] >= MAX_FAILED_ATTEMPTS:
            logger.warning(f"Multiple failed auth attempts from {ip}")
            # Send alert (email, Slack, etc.)

        raise HTTPException(status_code=401, detail="Invalid API key")

    # Reset on success
    failed_attempts.pop(request.client.host, None)
    return api_key
```

---

## Migration Guide

### Adding Auth to Existing Deployment

1. **Update server code**
   ```bash
   # Backup current rag_server.py
   cp rag_server.py rag_server.py.backup

   # Add authentication code
   # (Choose Option 1, 2, or 3 above)
   ```

2. **Update .env**
   ```bash
   # Add credentials
   echo "API_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" >> .env
   ```

3. **Rebuild containers**
   ```bash
   docker-compose down
   docker-compose build
   docker-compose up -d
   ```

4. **Update all clients**
   - Update mcp_client.py with auth
   - Update .env with credentials
   - Update .mcp.json with env vars
   - Restart Claude Code

5. **Test gradually**
   ```bash
   # Test one client first
   curl -H "X-API-Key: YOUR_KEY" http://YOUR_SERVER_IP:8001/health

   # Roll out to all clients
   ```

---

## Recommendation

**For Current Setup** (internal network, MVP):
- **Defer authentication** ✅
- Document setup (this file)
- Add in production hardening phase
- Firewall + network isolation sufficient for now

**For Production**:
- Use **API Key authentication** (Option 2)
- Add **HTTPS/TLS** with Nginx
- Implement **rate limiting**
- Enable **audit logging**
- Set up **monitoring & alerts**

---

## Quick Decision Matrix

| Scenario | Recommendation |
|----------|---------------|
| Internal network, trusted users | No auth (current) |
| Internal network, audit needed | API Key |
| External access, few users | API Key + HTTPS |
| External access, many users | JWT + HTTPS + Rate limit |
| Production/compliance required | JWT + HTTPS + All security features |

---

**Last Updated**: 2025-11-30 | **Version**: 1.0

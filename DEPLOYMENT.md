# Comic Flow Backend API - Deployment Guide

## Overview
This guide covers deploying the Comic Flow backend API for frontend integration.

**What's Deployed:** Backend API only (no frontend)  
**Server:** Gunicorn (production-grade WSGI)  
**Ports:** 5000  
**Timeout Protection:** All endpoints return within 2s using async processing

---

## Quick Start

### 1. Build Docker Image

```bash
docker build -t comic-flow-api:latest .
```

### 2. Run with Environment Variables

```bash
docker run -d \
  --name comic-flow-api \
  -p 5000:5000 \
  -e MONGO_URI="your_mongodb_uri" \
  -e MONGO_DB="comic_gen" \
  -e R2_ENDPOINT="your_r2_endpoint" \
  -e R2_ACCESS_KEY="your_access_key" \
  -e R2_SECRET_KEY="your_secret_key" \
  -e R2_BUCKET="your_bucket" \
  -e R2_PUBLIC_URL="https://pub-xxx.r2.dev" \
  -e BYTEPLUS_API_KEY="your_api_key" \
  -e BYTEPLUS_MODEL_SCRIPT="your_text_model" \
  -e BYTEPLUS_MODEL_IMAGE="your_image_model" \
  -e DEBUG="False" \
  comic-flow-api:latest
```

### 3. Verify Deployment

```bash
# Health check
curl http://localhost:5000/health

# API info
curl http://localhost:5000/

# API documentation
curl http://localhost:5000/api/v1/docs
```

---

## Production Deployment Options

### Option 1: AWS ECS/Fargate

1. **Push to ECR:**
```bash
# Authenticate
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin YOUR_ECR_URL

# Tag image
docker tag comic-flow-api:latest YOUR_ECR_URL/comic-flow-api:latest

# Push
docker push YOUR_ECR_URL/comic-flow-api:latest
```

2. **Create ECS Task Definition:**
   - Container: comic-flow-api
   - Port: 5000
   - Memory: 1GB
   - CPU: 0.5 vCPU
   - Environment variables from Secrets Manager

3. **Create ECS Service:**
   - Load balancer: Application Load Balancer
   - Target group: Port 5000
   - Health check: `/health`

### Option 2: Google Cloud Run

```bash
# Build and deploy
gcloud run deploy comic-flow-api \
  --source . \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --port 5000 \
  --set-env-vars="MONGO_URI=xxx,MONGO_DB=xxx,..."
```

### Option 3: Railway

1. Connect GitHub repository
2. Add environment variables in Railway dashboard
3. Deploy automatically from main branch

### Option 4: Docker Compose (VPS)

```yaml
# docker-compose.yml
version: '3.8'

services:
  api:
    image: comic-flow-api:latest
    ports:
      - "5000:5000"
    environment:
      - MONGO_URI=${MONGO_URI}
      - MONGO_DB=${MONGO_DB}
      - R2_ENDPOINT=${R2_ENDPOINT}
      - R2_ACCESS_KEY=${R2_ACCESS_KEY}
      - R2_SECRET_KEY=${R2_SECRET_KEY}
      - R2_BUCKET=${R2_BUCKET}
      - R2_PUBLIC_URL=${R2_PUBLIC_URL}
      - BYTEPLUS_API_KEY=${BYTEPLUS_API_KEY}
      - BYTEPLUS_MODEL_SCRIPT=${BYTEPLUS_MODEL_SCRIPT}
      - BYTEPLUS_MODEL_IMAGE=${BYTEPLUS_MODEL_IMAGE}
      - DEBUG=False
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:5000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
```

Run with:
```bash
docker-compose up -d
```

---

## API Endpoints for Frontend

### Base URL
```
Production: https://your-domain.com/api/v1
Local: http://localhost:5000/api/v1
```

### Authentication
Currently: None (add JWT middleware if needed)

### Core Endpoints

#### 1. Create Project
```http
POST /api/v1/project
Content-Type: application/json

{
  "user_id": "string",
  "concept": "A superhero saves the city"
}

Response: {
  "project_id": "xxx",
  "status": "concept_created"
}
```

#### 2. Generate Story (Streaming)
```http
GET /api/v1/stream/story/generate/{project_id}
Accept: text/event-stream

Response: Server-Sent Events
data: {"story": "...", "status": "generating"}
```

#### 3. Generate Characters (Async)
```http
POST /api/v1/characters/generate-single/{project_id}
Content-Type: application/json

{
  "character_id": "Hero"
}

Response: {"status": "generating"}

# Poll status
GET /api/v1/characters/status/{project_id}/Hero

Response: {
  "status": "complete",
  "image_url": "https://...",
  "thumb_url": "https://..."
}
```

#### 4. Generate Panels (Async)
```http
POST /api/v1/panels/regenerate
Content-Type: application/json

{
  "project_id": "xxx",
  "panel_id": "panel_01"
}

Response: {"status": "generating"}

# Poll status
GET /api/v1/panels/{panel_id}/status

Response: {
  "status": "complete",
  "image_url": "https://...",
  "thumb_url": "https://..."
}
```

#### 5. Generate PDF (Async)
```http
POST /api/v1/pdf/generate-async/{project_id}

Response: {"status": "generating"}

# Poll status
GET /api/v1/pdf/status/{project_id}

Response: {
  "status": "complete",
  "pdf_url": "https://..."
}
```

---

## Frontend Integration Guide

### Polling Pattern (for Async Endpoints)

```javascript
async function generateCharacter(projectId, characterId) {
  // 1. Start generation
  const startResponse = await fetch(`/api/v1/characters/generate-single/${projectId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ character_id: characterId })
  });
  
  // 2. Poll for completion
  while (true) {
    const statusResponse = await fetch(
      `/api/v1/characters/status/${projectId}/${characterId}`
    );
    const status = await statusResponse.json();
    
    if (status.status === 'complete') {
      return status.image_url;
    }
    
    if (status.status === 'error') {
      throw new Error(status.error);
    }
    
    // Wait 3 seconds before next poll
    await new Promise(resolve => setTimeout(resolve, 3000));
  }
}
```

### Server-Sent Events (for Streaming)

```javascript
function streamStory(projectId, onUpdate) {
  const eventSource = new EventSource(
    `/api/v1/stream/story/generate/${projectId}`
  );
  
  eventSource.onmessage = (event) => {
    const data = JSON.parse(event.data);
    onUpdate(data.story);
    
    if (data.status === 'complete') {
      eventSource.close();
    }
  };
  
  eventSource.onerror = () => {
    eventSource.close();
  };
}
```

---

## Environment Variables

### Required
```bash
MONGO_URI=mongodb+srv://...
MONGO_DB=comic_gen
R2_ENDPOINT=https://xxx.r2.cloudflarestorage.com
R2_ACCESS_KEY=xxx
R2_SECRET_KEY=xxx
R2_BUCKET=xxx
BYTEPLUS_API_KEY=xxx
BYTEPLUS_MODEL_SCRIPT=xxx
BYTEPLUS_MODEL_IMAGE=xxx
```

### Optional
```bash
R2_PUBLIC_URL=https://pub-xxx.r2.dev  # For direct image access
DEBUG=False  # Set to True for development
```

---

## Monitoring

### Health Check
```bash
# Heath endpoint (for load balancers)
GET /health

Response: {
  "status": "healthy",
  "service": "comic-generator-api"
}
```

### Logs
```bash
# View Gunicorn logs
docker logs -f comic-flow-api

# Filter errors only
docker logs comic-flow-api 2>&1 | grep ERROR
```

---

## Scaling Considerations

### Vertical Scaling
- Increase worker count in Dockerfile: `--workers 4`
- Increase memory: 2GB+ for production

### Horizontal Scaling
- Run multiple containers behind a load balancer
- All async processing stored in MongoDB (stateless)
- Safe to scale horizontally

### Performance
- **Concurrent users:** 50-100 per worker
- **Average response time:** < 200ms (status checks)
- **Generation time:** 10-20s (handled async)

---

## Security

### Recommended Production Settings

1. **Add CORS restriction:**
```python
# In app/main.py
CORS(app, origins=["https://your-frontend.com"])
```

2. **Add JWT authentication:**
```python
from flask_jwt_extended import JWTManager, jwt_required

app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY')
jwt = JWTManager(app)

@api_bp.route("/project", methods=["POST"])
@jwt_required()
def create_project():
    ...
```

3. **Rate limiting:**
```python
from flask_limiter import Limiter

limiter = Limiter(app, key_func=get_remote_address)

@api_bp.route("/project", methods=["POST"])
@limiter.limit("10 per minute")
def create_project():
    ...
```

---

## Troubleshooting

### Container won't start
```bash
# Check logs
docker logs comic-flow-api

# Verify environment variables
docker exec comic-flow-api env | grep MONGO
```

### BytePlus API not working
```bash
# Test inside container
docker exec comic-flow-api python -c "
from byteplussdkarkruntime import Ark
print('BytePlus SDK OK')
"
```

### Database connection issues
```bash
# Test MongoDB connection
docker exec comic-flow-api python -c "
from app.services.mongo_service import MongoService
mongo = MongoService()
print('MongoDB connection OK')
"
```

---

## Support

**Repository:** https://github.com/matchbest-group/comic-flow  
**Contact:** matchbestsoftwareaiml@gmail.com  

**Frontend Team:** Use `/api/v1/docs` endpoint for live API documentation

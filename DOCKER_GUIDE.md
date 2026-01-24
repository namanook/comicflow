# Docker Build & Run Guide for Comic Generator

## Prerequisites
1. Docker Desktop installed and running on Windows
2. PowerShell terminal

## Step 1: Build the Docker Image

```powershell
# Navigate to project directory
cd c:\Users\match\OneDrive\Pictures\Documents\comic_flow\comic_gen

# Build the Docker image (this will take 3-5 minutes)
docker build -t comic-generator:latest .
```

## Step 2: Create .env file for Docker (if deploying)

If you're running in production, create a separate `.env.production` file:

```powershell
# Copy your current .env as a template
Copy-Item .env .env.production
```

## Step 3: Run the Docker Container

### Option A: Run with .env file (Development)
```powershell
docker run -d `
  --name comic-gen-app `
  -p 5000:5000 `
  --env-file .env `
  comic-generator:latest
```

### Option B: Run with environment variables (Production)
```powershell
docker run -d `
  --name comic-gen-app `
  -p 5000:5000 `
  -e MONGO_URI="your-mongo-uri" `
  -e MONGO_DB="xelta-dev" `
  -e R2_ENDPOINT="your-r2-endpoint" `
  -e R2_ACCESS_KEY="your-access-key" `
  -e R2_SECRET_KEY="your-secret-key" `
  -e R2_BUCKET="xelta-ai" `
  -e BYTEPLUS_API_KEY="your-api-key" `
  -e BYTEPLUS_MODEL_SCRIPT="seed-1.6-250915" `
  -e BYTEPLUS_MODEL_IMAGE="seedream-4.5-251128" `
  -e JWT_SECRET="your-jwt-signing-secret" `
  -e CREDIT_SERVICE_BASE_URL="https://pmt.xelta.ai" `
  -e REDIS_URL="redis://localhost:6379" `
  -e ENABLE_CREDIT_SYSTEM="True" `
  -e DEBUG="False" `
  comic-generator:latest
```

## Step 4: Verify the Container is Running

```powershell
# Check container status
docker ps

# Check logs
docker logs comic-gen-app

# Check health
docker inspect --format='{{json .State.Health}}' comic-gen-app
```

## Step 5: Test the Application

```powershell
# Test health endpoint
curl http://localhost:5000/health

# Or open in browser
start http://localhost:5000
```

## Useful Docker Commands

```powershell
# Stop the container
docker stop comic-gen-app

# Start the container
docker start comic-gen-app

# Restart the container
docker restart comic-gen-app

# Remove the container
docker rm -f comic-gen-app

# View logs (live)
docker logs -f comic-gen-app

# Execute commands inside container
docker exec -it comic-gen-app bash

# Rebuild image after code changes
docker build -t comic-generator:latest --no-cache .
```

## Step 6: Push to Docker Registry (Optional)

```powershell
# Tag for Docker Hub
docker tag comic-generator:latest yourusername/comic-generator:latest

# Login to Docker Hub
docker login

# Push to Docker Hub
docker push yourusername/comic-generator:latest
```

## Troubleshooting

### Container exits immediately
```powershell
# Check logs for errors
docker logs comic-gen-app
```

### Port already in use
```powershell
# Find process using port 5000
Get-Process -Id (Get-NetTCPConnection -LocalPort 5000).OwningProcess

# Or use a different port
docker run -d --name comic-gen-app -p 8000:5000 --env-file .env comic-generator:latest
```

### Environment variables not loading
```powershell
# Verify .env file exists and has correct format (no spaces around =)
Get-Content .env

# Or pass variables individually with -e flag
```

## Production Deployment

For production deployment to cloud platforms:

### Docker Compose (Recommended)
Create `docker-compose.yml` for easier management

### Cloud Deployment
- **AWS ECS/Fargate**: Push to ECR and deploy
- **Google Cloud Run**: Deploy directly from container
- **Azure Container Instances**: Deploy from ACR
- **Railway/Render**: Connect GitHub and deploy

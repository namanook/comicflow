# Comic Flow - AI Comic Book Generator

AI-powered comic book generation platform using BytePlus AI for story, script, characters, and panel generation.

## Features

- ✅ **Story Generation** - AI generates comic stories from concepts
- ✅ **Script Generation** - Converts stories into panel-by-panel scripts
- ✅ **Character Generation** - Creates consistent character images
- ✅ **Panel Generation** - Generates comic book panels with AI
- ✅ **PDF Export** - Stitches panels into comic book pages
- ✅ **Async Processing** - Background generation avoids timeouts
- ✅ **Cloud Storage** - R2/S3 for image and PDF storage
- ✅ **MongoDB** - Persistent project data

## Tech Stack

### Backend
- **Flask** - Web framework
- **BytePlus AI** - LLM (text) and Seedream (images)
- **MongoDB** - Database
- **Cloudflare R2** - Object storage
- **Docker** - Containerization

### Key Dependencies
- `byteplus-python-sdk-v2` - BytePlus Ark SDK
- `pymongo` - MongoDB driver
- `boto3` - S3/R2 client
- `Pillow` - Image processing
- `reportlab` - PDF generation

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Environment Variables

Create `.env` file:

```bash
# MongoDB
MONGO_URI=your_mongodb_connection_string
MONGO_DB=comic_gen

# Cloudflare R2 Storage
R2_ENDPOINT=https://xxx.r2.cloudflarestorage.com
R2_ACCESS_KEY=your_access_key
R2_SECRET_KEY=your_secret_key
R2_BUCKET=your_bucket
R2_PUBLIC_URL=https://pub-xxx.r2.dev

# BytePlus AI
BYTEPLUS_API_KEY=your_api_key
BYTEPLUS_MODEL_SCRIPT=your_text_model_endpoint
BYTEPLUS_MODEL_IMAGE=your_image_model_endpoint

# Debug
DEBUG=True
```

### 3. Run Locally

```bash
python -m flask run
```

Or with the main file:
```bash
python app/main.py
```

## Docker Deployment

### Build Image

```bash
docker build -t comic-generator:latest .
```

### Run Container

```bash
docker run -d \
  --name comic-gen-app \
  -p 5000:5000 \
  --env-file .env \
  comic-generator:latest
```

### Check Status

```bash
# View logs
docker logs comic-gen-app

# Check health
curl http://localhost:5000/health
```

## API Endpoints

### Projects
- `POST /api/v1/project` - Create new project
- `GET /api/v1/project/{id}` - Get project (resume state)

### Story
- `GET /api/v1/stream/story/generate/{id}` - Generate story (streaming)
- `POST /api/v1/story/approve/{id}` - Approve story

### Script
- `GET /api/v1/stream/script/generate/{id}` - Generate script (streaming)
- `POST /api/v1/script/approve/{id}` - Approve script

### Characters
- `POST /api/v1/characters/extract/{id}` - Extract character names
- `POST /api/v1/characters/generate-single/{id}` - Generate character (async)
- `GET /api/v1/characters/status/{project_id}/{character_id}` - Poll status

### Panels
- `POST /api/v1/panels/regenerate` - Generate panel (async)
- `GET /api/v1/panels/{panel_id}/status` - Poll status

### PDF
- `POST /api/v1/pdf/generate/{id}` - Generate final comic PDF

## Architecture

### Async Processing Pattern

To avoid API gateway timeouts (30s limit):

1. **Client** → POST `/api/v1/panels/regenerate` → **Server** responds immediately (200 OK)
2. **Server** → Starts background thread for generation
3. **Client** → Polls GET `/api/v1/panels/{id}/status` every 3 seconds
4. **Server** → Returns `status: "complete"` with image URL when done

This pattern is used for:
- Character generation (10-15s)
- Panel generation (10-30s)
- Cover generation (10-20s)

## Production Recommendations

### 1. Use Gunicorn (Production WSGI Server)

Update `Dockerfile` CMD:
```dockerfile
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "120", "app.main:app"]
```

### 2. Set R2_PUBLIC_URL

For faster image loading without pre-signed URLs

### 3. Scale Considerations

Current threading works for moderate traffic. For high scale:
- **Option A**: Multiple containers + load balancer
- **Option B**: Celery + Redis for distributed tasks
- **Option C**: AWS Lambda for serverless

## Development

### Project Structure

```
comic_gen/
├── app/
│   ├── controllers/      # Business logic
│   ├── services/         # External services (BytePlus, S3, MongoDB)
│   ├── routes/           # API endpoints
│   ├── models/           # Data models
│   ├── static/           # Frontend files
│   ├── config.py         # Configuration
│   └── main.py           # Flask app
├── Dockerfile
├── requirements.txt
└── .env (not in git!)
```

### Adding New Endpoints

1. Create controller in `app/controllers/`
2. Add route in `app/routes/api_router.py`
3. Use threading for long-running tasks
4. Return immediately, provide status endpoint

## Troubleshooting

### BytePlus SDK Not Found

```bash
pip install byteplus-python-sdk-v2>=3.0.0
pip install byteplus-sdk>=1.0.51
```

### Docker Build Fails

```bash
# Clean cache
docker builder prune -a -f

# Rebuild
docker build -t comic-generator:latest --no-cache .
```

### Environment Variables Not Loading

```bash
# Verify .env file exists
cat .env

# Stop and recreate container
docker stop comic-gen-app
docker rm comic-gen-app
docker run -d --name comic-gen-app -p 5000:5000 --env-file .env comic-generator:latest
```

## License

MIT

## Contact

Email: matchbestsoftwareaiml@gmail.com
GitHub: https://github.com/namanmatchbest/comic_floww

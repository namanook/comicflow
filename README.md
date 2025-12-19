# Comic Flow - AI Comic Book Generator (API) 🚀

**Production API**: `https://comicflow.xelta.ai`

AI-powered comic book generation backend using BytePlus AI for story, script, characters, and panel generation. Designed for seamless integration with Flutter, React, and other frontend platforms.

## 🌟 Key Features

- ✅ **Story Generation** - AI generates comic stories from concepts (Streaming SSE)
- ✅ **Script Generation** - Converts stories into panel-by-panel scripts (Streaming SSE)
- ✅ **Character Generation** - Creates consistent character images (Async Background Tasks)
- ✅ **Panel Generation** - Generates comic book panels with AI (Async Background Tasks)
- ✅ **PDF Export** - Stitches panels into comic book pages (Async Background Tasks)
- ✅ **Stateless / Project-Based** - Resume any project via `project_id`
- ✅ **Timeout-Proof** - All heavy tasks are asynchronous to avoid 30s API Gateway limits

---

## 📚 Documentation

Detailed guides for developers:

1.  **[API Reference & Integration Guide](api_v1_docs.json)**: Full list of endpoints, requests, and responses.
2.  **[Flutter Integration Guide](docs/FLUTTER_INTEGRATION_GUIDE.md)**: Dart models, services, and polling patterns.
3.  **[Deployment Guide](DEPLOYMENT.md)**: How to deploy the backend to AWS, GCP, or Railway.

---

## 🛠️ API Quick Stats

| Endpoint Group | Method | Pattern | Response Time |
| :--- | :--- | :--- | :--- |
| **Projects** | POST/GET | Direct | < 1s |
| **Story/Script** | GET | SSE (Stream) | Instant start |
| **Characters** | POST | Async Task | < 1s (Returns status) |
| **Panels** | POST | Async Task | < 1s (Returns status) |
| **PDF** | POST | Async Task | < 1s (Returns status) |

---

## 🚀 Quick Local Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Environment Variables (`.env`)
```bash
MONGO_URI=your_mongodb_uri
R2_ENDPOINT=https://xxx.r2.cloudflarestorage.com
BYTEPLUS_API_KEY=your_api_key
# See DEPLOYMENT.md for full list
```

### 3. Run with Gunicorn (Production)
```bash
gunicorn --bind 0.0.0.0:5000 --workers 2 --timeout 120 app.main:app
```

---

## ☁️ Cloud Storage & Database

- **MongoDB**: Stores project descriptions, chat history, and image metadata.
- **Cloudflare R2**: Used for high-speed image and PDF storage with public direct URLs.
- **BytePlus Ark**: Powers the text LLM and Image generation models.

---

## 🤝 Support & Contribution

**Matchbest Software AI/ML Team**
- **Email**: matchbestsoftwareaiml@gmail.com
- **Main Repo**: [github.com/matchbest-group/comic-flow](https://github.com/matchbest-group/comic-flow)

Developed with ❤️ by **Antigravity AI Team**.

# syntax=docker/dockerfile:1

# Use Python 3.11 slim image with pinned version for reproducibility
FROM python:3.11.11-slim-bookworm

# Set working directory
WORKDIR /app

# Set environment variables for Python optimization
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PAGER=cat \
    FLASK_APP=app.main:app \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies (--no-install-recommends for security)
# Combine install and cleanup in single layer
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    gcc \
    g++ && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# Create non-root user for security (S7019, S6472)
RUN groupadd --gid 1000 comicflow && \
    useradd --uid 1000 --gid comicflow --shell /bin/bash --create-home comicflow

# Copy requirements first for better caching
COPY --chown=comicflow:comicflow requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code with proper ownership
COPY --chown=comicflow:comicflow . .

# Create necessary directories with proper ownership
RUN mkdir -p /app/logs && chown -R comicflow:comicflow /app/logs

# Switch to non-root user (Security best practice)
USER comicflow

# Expose port (non-privileged port as non-root user)
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')" || exit 1

# Run with Gunicorn (production-grade WSGI server)
# --workers 2: Use 2 worker processes
# --timeout 120: Allow 2 minutes for long requests
# --bind 0.0.0.0:5000: Listen on all interfaces
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "120", "--access-logfile", "-", "--error-logfile", "-", "app.main:app"]

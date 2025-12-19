# Comic Flow API - Manual Testing Commands
# Base URL: https://comicflow.xelta.ai

## Basic Health Checks

# 1. Health Check
curl https://comicflow.xelta.ai/health

# 2. API Info
curl https://comicflow.xelta.ai/

# 3. API Documentation
curl https://comicflow.xelta.ai/api/v1/docs

## Full Workflow Test

# Step 1: Create Project
curl -X POST https://comicflow.xelta.ai/api/v1/project \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test_user", "concept": "A brave mouse saves a cat"}'

# Copy the project_id from response, then use it below:
# Replace YOUR_PROJECT_ID with actual ID

## Step 2: Generate Story (Stream - use browser)
# Open in browser:
# https://comicflow.xelta.ai/api/v1/stream/story/generate/YOUR_PROJECT_ID

## Step 3: Approve Story
curl -X POST https://comicflow.xelta.ai/api/v1/story/approve/YOUR_PROJECT_ID

## Step 4: Generate Script (Stream - use browser)
# Open in browser:
# https://comicflow.xelta.ai/api/v1/stream/script/generate/YOUR_PROJECT_ID

## Step 5: Approve Script
curl -X POST https://comicflow.xelta.ai/api/v1/script/approve/YOUR_PROJECT_ID

## Step 6: Extract Characters
curl -X POST https://comicflow.xelta.ai/api/v1/characters/extract/YOUR_PROJECT_ID

## Step 7: Generate Character (Async)
curl -X POST https://comicflow.xelta.ai/api/v1/characters/generate-single/YOUR_PROJECT_ID \
  -H "Content-Type: application/json" \
  -d '{"character_id": "Mouse"}'

## Step 8: Check Character Status (Poll every 3 seconds)
curl https://comicflow.xelta.ai/api/v1/characters/status/YOUR_PROJECT_ID/Mouse

## Step 9: Approve Characters
curl -X POST https://comicflow.xelta.ai/api/v1/characters/approve/YOUR_PROJECT_ID

## Step 10: Generate Panel (Async)
curl -X POST https://comicflow.xelta.ai/api/v1/panels/regenerate \
  -H "Content-Type: application/json" \
  -d '{"project_id": "YOUR_PROJECT_ID", "panel_id": "panel_01"}'

## Step 11: Check Panel Status
curl https://comicflow.xelta.ai/api/v1/panels/panel_01/status

## Step 12: Generate PDF (Async - Recommended)
curl -X POST https://comicflow.xelta.ai/api/v1/pdf/generate-async/YOUR_PROJECT_ID

## Step 13: Check PDF Status
curl https://comicflow.xelta.ai/api/v1/pdf/status/YOUR_PROJECT_ID

## Get Project Status Anytime
curl https://comicflow.xelta.ai/api/v1/project/YOUR_PROJECT_ID

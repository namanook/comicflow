# Comic Flow API - Production Testing Script
# Base URL: https://comicflow.xelta.ai

$baseUrl = "https://comicflow.xelta.ai"

Write-Host "================================" -ForegroundColor Cyan
Write-Host "Comic Flow API - Testing Suite" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# Test 1: Health Check
Write-Host "Test 1: Health Check" -ForegroundColor Yellow
$response = Invoke-RestMethod -Uri "$baseUrl/health" -Method Get
Write-Host "✓ Status: $($response.status)" -ForegroundColor Green
Write-Host ""

# Test 2: API Info
Write-Host "Test 2: API Info" -ForegroundColor Yellow
$response = Invoke-RestMethod -Uri "$baseUrl/" -Method Get
Write-Host "✓ Service: $($response.service)" -ForegroundColor Green
Write-Host "✓ Version: $($response.version)" -ForegroundColor Green
Write-Host ""

# Test 3: Create Project
Write-Host "Test 3: Create Project" -ForegroundColor Yellow
$projectData = @{
    user_id = "test_user_001"
    concept = "A brave cat saves a mouse from danger"
} | ConvertTo-Json

$project = Invoke-RestMethod -Uri "$baseUrl/api/v1/project" -Method Post -Body $projectData -ContentType "application/json"
$projectId = $project.project_id
Write-Host "✓ Project created: $projectId" -ForegroundColor Green
Write-Host ""

# Test 4: Generate Story (Streaming - just check endpoint exists)
Write-Host "Test 4: Story Generation Endpoint" -ForegroundColor Yellow
Write-Host "✓ Endpoint: $baseUrl/api/v1/stream/story/generate/$projectId" -ForegroundColor Green
Write-Host "  (Use browser or EventSource to test streaming)" -ForegroundColor Gray
Write-Host ""

# Test 5: Get Project
Write-Host "Test 5: Get Project" -ForegroundColor Yellow
$project = Invoke-RestMethod -Uri "$baseUrl/api/v1/project/$projectId" -Method Get
Write-Host "✓ Retrieved project: $($project._id)" -ForegroundColor Green
Write-Host "✓ Status: $($project.status)" -ForegroundColor Green
Write-Host ""

Write-Host "================================" -ForegroundColor Cyan
Write-Host "Basic Tests Complete!" -ForegroundColor Green
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "1. Test story generation in browser: $baseUrl/api/v1/stream/story/generate/$projectId"
Write-Host "2. Approve story: POST $baseUrl/api/v1/story/approve/$projectId"
Write-Host "3. Generate script: GET $baseUrl/api/v1/stream/script/generate/$projectId"
Write-Host "4. Continue workflow through characters, panels, and PDF"
Write-Host ""
Write-Host "Project ID for testing: $projectId" -ForegroundColor Cyan

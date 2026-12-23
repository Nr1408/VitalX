Write-Host "Building VitalX frontend..." -ForegroundColor Cyan
Set-Location web
npm ci
npm run build
Set-Location ..

Write-Host "Frontend build completed" -ForegroundColor Green

Write-Host "Copying web files to API directory..." -ForegroundColor Cyan
if (-not (Test-Path "api/web")) {
    New-Item -ItemType Directory -Path "api/web" -Force | Out-Null
}
Copy-Item -Path "web/dist/*" -Destination "api/web/" -Recurse -Force

Write-Host "Web files copied to api/web/" -ForegroundColor Green
Write-Host "Build complete!" -ForegroundColor Green

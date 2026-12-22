# Start VitalX API + Web Dashboard in separate PowerShell windows
Write-Host "Starting VitalX API on http://0.0.0.0:8000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location C:\VitalX\apps\api; .\.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000"

Start-Sleep -Seconds 2

Write-Host "Starting VitalX Web Dashboard on http://localhost:5173 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location C:\VitalX\apps\web; npm run dev"

Write-Host "VitalX launched! Open http://localhost:5173 in your browser." -ForegroundColor White

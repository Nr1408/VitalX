# Update Git repo with fixed build.sh and push to Vercel

Write-Host "🔧 Updating Vercel deployment with fixed build.sh..." -ForegroundColor Cyan
Write-Host ""

# Navigate to Vercel folder
Set-Location C:\VitalX\artifacts\vitalx-vercel

# Check if it's a git repo
if (-not (Test-Path .git)) {
    Write-Host "❌ Not a git repository. Initializing..." -ForegroundColor Yellow
    git init
    git add .
    git commit -m "Initial commit with Playwright support"
    Write-Host "✅ Git repo initialized" -ForegroundColor Green
    Write-Host ""
    Write-Host "⚠️ You need to connect this to Vercel:" -ForegroundColor Yellow
    Write-Host "   1. Go to https://vercel.com/dashboard" -ForegroundColor White
    Write-Host "   2. Your vitalx project → Settings → Git" -ForegroundColor White
    Write-Host "   3. Connect to this repository" -ForegroundColor White
    Write-Host ""
    Write-Host "OR deploy directly with:" -ForegroundColor Yellow
    Write-Host "   vercel --prod" -ForegroundColor White
} else {
    Write-Host "✅ Git repo found" -ForegroundColor Green
    
    # Stage the updated build.sh
    Write-Host "📝 Staging updated build.sh..." -ForegroundColor Cyan
    git add build.sh
    
    # Check if there are changes
    $status = git status --porcelain
    if ($status) {
        Write-Host "✅ Changes detected" -ForegroundColor Green
        
        # Commit
        Write-Host "💾 Committing changes..." -ForegroundColor Cyan
        git commit -m "Fix Playwright install command - remove --only-shell flag"
        
        Write-Host ""
        Write-Host "🚀 Push to Vercel with:" -ForegroundColor Yellow
        Write-Host "   git push origin main" -ForegroundColor White
        Write-Host ""
        Write-Host "OR if using Vercel Git integration, it will auto-deploy on push" -ForegroundColor Cyan
    } else {
        Write-Host "⚠️ No changes to commit. build.sh already up to date?" -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "════════════════════════════════════════════════════════" -ForegroundColor DarkGray
Write-Host "  ALTERNATIVE: Deploy directly with Vercel CLI" -ForegroundColor Cyan
Write-Host "════════════════════════════════════════════════════════" -ForegroundColor DarkGray
Write-Host ""
Write-Host "If you don't want to use Git, run:" -ForegroundColor White
Write-Host "   cd C:\VitalX\artifacts\vitalx-vercel" -ForegroundColor Yellow
Write-Host "   vercel --prod" -ForegroundColor Yellow
Write-Host ""

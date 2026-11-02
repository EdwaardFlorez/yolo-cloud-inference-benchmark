$ErrorActionPreference = "Stop"

$GitSha = (
    git rev-parse --short HEAD
).Trim()

if (-not $GitSha) {
    throw "No se pudo obtener Git SHA."
}

Write-Host "Git SHA: $GitSha"

docker build `
    -t "yolo-fastapi:$GitSha" `
    "src/inference-api"

docker build `
    -t "yolo-triton:$GitSha" `
    "src/triton"

Write-Host ""
Write-Host "Imágenes generadas:"
Write-Host "yolo-fastapi:$GitSha"
Write-Host "yolo-triton:$GitSha"
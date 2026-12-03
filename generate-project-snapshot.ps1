$ErrorActionPreference = "Stop"

# ============================================================

# PROJECT SNAPSHOT GENERATOR

# ============================================================

# Genera un archivo PROJECT_SNAPSHOT.md que contiene:

#

# 1. Informacion general del repositorio Git

# 2. Estado actual de Git

# 3. Arbol completo de archivos

# 4. Contenido de archivos de codigo/configuracion/documentacion

#

# Caracteristicas:

#

# - Respeta .gitignore

# - Incluye archivos trackeados y nuevos no ignorados

# - Evita copiar archivos potencialmente sensibles

# - Omite archivos binarios o demasiado grandes

# - Muestra barra de progreso

# - Mantiene PROJECT_SNAPSHOT.md abierto una sola vez para

# reducir conflictos con OneDrive

# ============================================================

# ============================================================

# INICIO

# ============================================================

$stopwatch = [System.Diagnostics.Stopwatch]::StartNew()

$root = (Get-Location).Path
$outputFile = Join-Path $root "PROJECT_SNAPSHOT.md"

Write-Host ""
Write-Host "============================================================"
Write-Host " GENERANDO SNAPSHOT DEL PROYECTO"
Write-Host "============================================================"
Write-Host ""
Write-Host "Raiz:"
Write-Host $root
Write-Host ""

# ============================================================

# CONFIGURACION

# ============================================================

# Tamaño maximo permitido para copiar el contenido

# completo de un archivo.

$maxFileSize = 500KB

# Extensiones consideradas archivos de texto.

$textExtensions = @(
".py",
".tf",
".tfvars",
".hcl",
".json",
".yaml",
".yml",
".md",
".txt",
".toml",
".ini",
".cfg",
".conf",
".xml",
".html",
".css",
".scss",
".js",
".jsx",
".ts",
".tsx",
".java",
".cs",
".go",
".rs",
".sql",
".sh",
".ps1",
".bat",
".cmd",
".dsl",
".properties",
".proto",
".pbtxt"
)

# Archivos especiales de texto.

$specialTextFiles = @(
"Dockerfile",
"docker-compose.yml",
"docker-compose.yaml",
"Makefile",
"Jenkinsfile",
".gitignore",
".gitattributes",
".dockerignore",
".editorconfig",
"requirements.txt",
"requirements-dev.txt",
"pyproject.toml",
"package.json",
"package-lock.json",
"README",
"README.md"
)

# ============================================================

# ARCHIVOS SENSIBLES

# ============================================================

#

# Estos archivos pueden aparecer en el arbol,

# pero NO se copiara su contenido.

# ============================================================

$sensitivePatterns = @(
    "^\.env$",
"^\.env\..+$",
    "^terraform\.tfvars$",
"^terraform\.tfvars\.json$",
    "\.pem$",
"\.key$",
    "\.pfx$",
"\.p12$",
    "^id_rsa$",
"^id_ed25519$",
    "credentials\.json$",
"service-account.\*\.json$"
)

# ============================================================

# ARCHIVOS EXCLUIDOS COMPLETAMENTE

# ============================================================

$excludedFiles = @(
"PROJECT_SNAPSHOT.md",
"generate-project-snapshot.ps1"
)

# ============================================================
# DIRECTORIOS QUE NO DEBEN APARECER EN EL SNAPSHOT
# ============================================================

$excludedDirectoryNames = @(
    ".git",
    ".venv",
    "venv",
    "venv_export",
    "env",
    ".env",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    "node_modules",
    ".terraform",
    "dist",
    "build",
    "coverage",
    ".coverage",
    "htmlcov"
)

# ============================================================
# FUNCION:
# Determina si una ruta pertenece a un directorio excluido
# ============================================================

function Test-ExcludedPath {

    param(
        [string]$RelativePath
    )

    $normalizedPath = $RelativePath -replace "\\", "/"

    $parts = $normalizedPath -split "/"

    foreach ($part in $parts) {

        if ($excludedDirectoryNames -contains $part) {
            return $true
        }
    }

    return $false
}

# ============================================================

# FUNCION:

# Determinar si un archivo es potencialmente sensible

# ============================================================

function Test-SensitiveFile {

    param(
        [string]$FileName
    )

    foreach ($pattern in $sensitivePatterns) {

        if ($FileName -match $pattern) {
            return $true
        }
    }

    return $false

}

# ============================================================

# FUNCION:

# Determinar si un archivo debe tratarse como texto

# ============================================================

function Test-TextFile {

    param(
        [System.IO.FileInfo]$File
    )

    if ($textExtensions -contains $File.Extension.ToLower()) {
        return $true
    }


    if ($specialTextFiles -contains $File.Name) {
        return $true
    }


    # Ejemplo:
    # terraform.tfvars.example
    # .env.example
    if ($File.Name -match "\.example$") {
        return $true
    }


    # Dockerfile.fastapi
    # Dockerfile.triton
    if ($File.Name -match "^Dockerfile(\..+)?$") {
        return $true
    }


    return $false

}

# ============================================================

# ETAPA 1/5

# VALIDAR REPOSITORIO GIT

# ============================================================

Write-Host "[1/5] Validando repositorio Git..."

try {

    $insideGit = git rev-parse --is-inside-work-tree 2>$null

}
catch {

    Write-Host ""
    Write-Host "ERROR:"
    Write-Host "Esta carpeta no parece ser un repositorio Git."
    Write-Host ""
    Write-Host "Ejecuta:"
    Write-Host ""
    Write-Host "git status"
    Write-Host ""

    exit 1

}

if ($insideGit -ne "true") {

    Write-Host ""
    Write-Host "ERROR:"
    Write-Host "Ejecuta este script desde la raiz del repositorio Git."
    Write-Host ""

    exit 1

}

# ============================================================

# INFORMACION DEL REPOSITORIO

# ============================================================

$repositoryName = Split-Path $root -Leaf

$branch = git branch --show-current

$commit = git rev-parse HEAD

$shortCommit = git rev-parse --short HEAD

# ============================================================

# ESTADO GIT

# ============================================================

$status = @(git status --short)

if ($status.Count -eq 0) {

    $statusText = "Working tree clean"

}
else {

    $statusText = $status -join [Environment]::NewLine

}

Write-Host " OK"
Write-Host ""

# ============================================================

# ETAPA 2/5

# OBTENER ARCHIVOS

# ============================================================

Write-Host "[2/5] Obteniendo archivos desde Git..."

# git ls-files:

#

# --cached

# archivos trackeados

#

# --others

# archivos nuevos no trackeados

#

# --exclude-standard

# respeta .gitignore y exclusiones Git

$files = @(

    git ls-files `
        --cached `
        --others `
        --exclude-standard |

    Where-Object {

        $relativePath = $_

        if (-not $relativePath) {
            return $false
        }


        # Excluir archivos especificos
        if (
            $excludedFiles -contains
            (Split-Path $relativePath -Leaf)
        ) {
            return $false
        }


        # Excluir directorios como:
        # venv/
        # .venv/
        # __pycache__/
        # node_modules/
        # .terraform/
        if (Test-ExcludedPath -RelativePath $relativePath) {
            return $false
        }


        return $true
    } |

    Sort-Object -Unique
)

$totalFiles = $files.Count

Write-Host " Archivos detectados: $totalFiles"
Write-Host ""

# ============================================================

# ETAPA 3/5

# CONSTRUIR ARBOL EN MEMORIA

# ============================================================

Write-Host "[3/5] Construyendo arbol del proyecto..."

$tree = @{}

$currentTreeFile = 0

foreach ($relativePath in $files) {

    $currentTreeFile++

    if ($totalFiles -gt 0) {

        $treePercent = [Math]::Floor(
            ($currentTreeFile / $totalFiles) * 100
        )

    }
    else {

        $treePercent = 100
    }


    $progressParams = @{
    Id              = 1
    Activity        = "Construyendo arbol del proyecto"
    Status          = "$currentTreeFile de $totalFiles archivos"
    PercentComplete = $treePercent
    }

    Write-Progress @progressParams


    $normalizedPath = $relativePath -replace "\\", "/"

    $parts = $normalizedPath -split "/"

    $node = $tree


    foreach ($part in $parts) {

        if (-not $node.ContainsKey($part)) {

            $node[$part] = @{}

        }

        $node = $node[$part]
    }

}

Write-Progress -Id 1 -Activity "Construyendo arbol del proyecto" -Completed

Write-Host " OK"
Write-Host ""

# ============================================================

# CONTADORES

# ============================================================

$includedCount = 0
$skippedCount = 0
$sensitiveCount = 0
$largeCount = 0
$binaryCount = 0
$errorCount = 0
$missingCount = 0

# ============================================================

# ETAPA 4/5

# PREPARAR ARCHIVO DE SALIDA

# ============================================================

Write-Host "[4/5] Preparando PROJECT_SNAPSHOT.md..."

# ------------------------------------------------------------

# Eliminar snapshot anterior

# ------------------------------------------------------------

if (Test-Path -LiteralPath $outputFile) {

    try {

        Remove-Item `
            -LiteralPath $outputFile `
            -Force `
            -ErrorAction Stop

    }
    catch {

        Write-Host ""
        Write-Host "ERROR:"
        Write-Host "No se pudo eliminar el snapshot anterior:"
        Write-Host ""
        Write-Host $outputFile
        Write-Host ""
        Write-Host "Probablemente PROJECT_SNAPSHOT.md esta abierto."
        Write-Host ""
        Write-Host "Cierra el archivo en VS Code, Notepad u otro programa"
        Write-Host "y vuelve a ejecutar el script."
        Write-Host ""
        Write-Host $_.Exception.Message
        Write-Host ""

        exit 1
    }

}

# ============================================================

# STREAMWRITER

# ============================================================

#

# Abrimos PROJECT_SNAPSHOT.md UNA SOLA VEZ.

#

# Esto evita el problema anterior de usar Add-Content

# cientos de veces mientras OneDrive intenta sincronizarlo.

# ============================================================

$utf8 = New-Object System.Text.UTF8Encoding($false)

$fileStream = $null
$writer = $null

try {

    $fileStream = New-Object System.IO.FileStream(
        $outputFile,
        [System.IO.FileMode]::Create,
        [System.IO.FileAccess]::Write,
        [System.IO.FileShare]::Read
    )


    $writer = New-Object System.IO.StreamWriter(
        $fileStream,
        $utf8
    )


    # ========================================================
    # FUNCION DE ESCRITURA
    # ========================================================

    function Write-Line {

        param(
            [AllowEmptyString()]
            [string]$Text = ""
        )

        $writer.WriteLine($Text)
    }


    # ========================================================
    # FUNCION:
    # ESCRIBIR ARBOL RECURSIVAMENTE
    # ========================================================

    function Write-TreeNode {

        param(
            [hashtable]$Node,
            [string]$Prefix = ""
        )


        $keys = @(
            $Node.Keys |
            Sort-Object
        )


        for ($i = 0; $i -lt $keys.Count; $i++) {

            $key = $keys[$i]

            $child = $Node[$key]

            $isLast = (
                $i -eq ($keys.Count - 1)
            )


            if ($isLast) {

                $branch = "\-- "

                $newPrefix = $Prefix + "    "

            }
            else {

                $branch = "|-- "

                $newPrefix = $Prefix + "|   "

            }


            Write-Line "$Prefix$branch$key"


            if ($child.Count -gt 0) {

                Write-TreeNode `
                    -Node $child `
                    -Prefix $newPrefix

            }
        }
    }


    # ========================================================
    # CABECERA
    # ========================================================

    Write-Line "# PROJECT SNAPSHOT"
    Write-Line ""
    Write-Line "Este archivo representa el estado actual del repositorio."
    Write-Line ""
    Write-Line "## Repository information"
    Write-Line ""
    Write-Line "Repository: $repositoryName"
    Write-Line ""
    Write-Line "Root: $root"
    Write-Line ""
    Write-Line "Branch: $branch"
    Write-Line ""
    Write-Line "Commit: $commit"
    Write-Line ""
    Write-Line "Short commit: $shortCommit"
    Write-Line ""
    Write-Line "Total files detected: $totalFiles"
    Write-Line ""
    Write-Line "---"
    Write-Line ""
    Write-Line "# GIT STATUS"
    Write-Line ""
    Write-Line '```text'
    Write-Line $statusText
    Write-Line '```'
    Write-Line ""
    Write-Line "---"
    Write-Line ""
    Write-Line "# PROJECT TREE"
    Write-Line ""
    Write-Line '```text'
    Write-Line $repositoryName


    # ========================================================
    # ESCRIBIR ARBOL
    # ========================================================

    Write-TreeNode -Node $tree


    Write-Line '```'
    Write-Line ""
    Write-Line "---"
    Write-Line ""
    Write-Line "# FILE CONTENTS"
    Write-Line ""
    Write-Line "A continuacion se muestra el contenido actual de los archivos"
    Write-Line "de texto relevantes del proyecto."
    Write-Line ""
    Write-Line "Los archivos potencialmente sensibles, binarios o demasiado"
    Write-Line "grandes aparecen identificados, pero su contenido no se copia."
    Write-Line ""


    Write-Host "      OK"
    Write-Host ""


    # ========================================================
    # ETAPA 5/5
    # COPIAR ARCHIVOS
    # ========================================================

    Write-Host "[5/5] Copiando contenido de archivos..."
    Write-Host ""


    $currentFile = 0


    foreach ($relativePath in $files) {

        $currentFile++


        # ----------------------------------------------------
        # CALCULAR PORCENTAJE
        # ----------------------------------------------------

        if ($totalFiles -gt 0) {

            $percentComplete = [Math]::Floor(
                ($currentFile / $totalFiles) * 100
            )

        }
        else {

            $percentComplete = 100
        }


        # ----------------------------------------------------
        # ACORTAR RUTA PARA MOSTRARLA
        # ----------------------------------------------------

        $displayFile = $relativePath

        if ($displayFile.Length -gt 90) {

            $displayFile = "..." + $displayFile.Substring(
                $displayFile.Length - 87
            )

        }


        # ----------------------------------------------------
        # MOSTRAR PROGRESO
        # ----------------------------------------------------

        $progressParams = @{
            Id               = 2
            Activity         = "Generando PROJECT_SNAPSHOT.md"
            Status           = "[$currentFile / $totalFiles] $displayFile"
            CurrentOperation = "$percentComplete% completado"
            PercentComplete  = $percentComplete
        }

        Write-Progress @progressParams


        $fullPath = Join-Path $root $relativePath


        # ====================================================
        # VALIDAR EXISTENCIA
        # ====================================================

        if (-not (
            Test-Path `
                -LiteralPath $fullPath `
                -PathType Leaf
        )) {

            $missingCount++
            $skippedCount++

            continue
        }


        $file = Get-Item `
            -LiteralPath $fullPath


        # ====================================================
        # ARCHIVO SENSIBLE
        # ====================================================

        if (
            Test-SensitiveFile `
                -FileName $file.Name
        ) {

            Write-Line ""
            Write-Line "============================================================"
            Write-Line "FILE: $relativePath"
            Write-Line "============================================================"
            Write-Line ""
            Write-Line "[CONTENIDO OMITIDO: ARCHIVO POTENCIALMENTE SENSIBLE]"
            Write-Line ""
            Write-Line "Por seguridad este archivo aparece en la estructura,"
            Write-Line "pero su contenido no fue copiado."
            Write-Line ""
            Write-Line "============================================================"
            Write-Line "END FILE: $relativePath"
            Write-Line "============================================================"

            $sensitiveCount++
            $skippedCount++

            continue
        }


        # ====================================================
        # ARCHIVO DEMASIADO GRANDE
        # ====================================================

        if ($file.Length -gt $maxFileSize) {

            $fileSizeKB = [Math]::Round(
                $file.Length / 1KB,
                2
            )


            Write-Line ""
            Write-Line "============================================================"
            Write-Line "FILE: $relativePath"
            Write-Line "============================================================"
            Write-Line ""
            Write-Line "[CONTENIDO OMITIDO: ARCHIVO DEMASIADO GRANDE]"
            Write-Line ""
            Write-Line "Size: $fileSizeKB KB"
            Write-Line ""
            Write-Line "Maximum allowed: $([Math]::Round($maxFileSize / 1KB, 2)) KB"
            Write-Line ""
            Write-Line "============================================================"
            Write-Line "END FILE: $relativePath"
            Write-Line "============================================================"

            $largeCount++
            $skippedCount++

            continue
        }


        # ====================================================
        # ARCHIVO BINARIO / NO TEXTUAL
        # ====================================================

        if (-not (
            Test-TextFile `
                -File $file
        )) {

            Write-Line ""
            Write-Line "============================================================"
            Write-Line "FILE: $relativePath"
            Write-Line "============================================================"
            Write-Line ""
            Write-Line "[CONTENIDO OMITIDO: ARCHIVO BINARIO O TIPO NO INCLUIDO]"
            Write-Line ""
            Write-Line "El archivo existe dentro del proyecto y aparece"
            Write-Line "en el arbol, pero su contenido no se copia."
            Write-Line ""
            Write-Line "============================================================"
            Write-Line "END FILE: $relativePath"
            Write-Line "============================================================"

            $binaryCount++
            $skippedCount++

            continue
        }


        # ====================================================
        # LEER ARCHIVO DE TEXTO
        # ====================================================

        try {

            $content = Get-Content `
                -LiteralPath $fullPath `
                -Raw `
                -ErrorAction Stop


            if ($null -eq $content) {

                $content = "[ARCHIVO VACIO]"

            }


            Write-Line ""
            Write-Line "============================================================"
            Write-Line "FILE: $relativePath"
            Write-Line "============================================================"
            Write-Line ""
            Write-Line $content
            Write-Line ""
            Write-Line "============================================================"
            Write-Line "END FILE: $relativePath"
            Write-Line "============================================================"


            $includedCount++

        }
        catch {

            Write-Line ""
            Write-Line "============================================================"
            Write-Line "FILE: $relativePath"
            Write-Line "============================================================"
            Write-Line ""
            Write-Line "[ERROR AL LEER EL ARCHIVO]"
            Write-Line ""
            Write-Line $_.Exception.Message
            Write-Line ""
            Write-Line "============================================================"
            Write-Line "END FILE: $relativePath"
            Write-Line "============================================================"


            $errorCount++
            $skippedCount++
        }
    }


    # ========================================================
    # CERRAR BARRA DE PROGRESO
    # ========================================================

    Write-Progress -Id 2 -Activity "Generando PROJECT_SNAPSHOT.md" -Completed


    # ========================================================
    # RESUMEN FINAL
    # ========================================================

    Write-Line ""
    Write-Line "---"
    Write-Line ""
    Write-Line "# SNAPSHOT SUMMARY"
    Write-Line ""
    Write-Line "Repository: $repositoryName"
    Write-Line ""
    Write-Line "Branch: $branch"
    Write-Line ""
    Write-Line "Commit: $shortCommit"
    Write-Line ""
    Write-Line "Total files detected: $totalFiles"
    Write-Line ""
    Write-Line "Files with content included: $includedCount"
    Write-Line ""
    Write-Line "Files skipped: $skippedCount"
    Write-Line ""
    Write-Line "Sensitive files omitted: $sensitiveCount"
    Write-Line ""
    Write-Line "Large files omitted: $largeCount"
    Write-Line ""
    Write-Line "Binary / unsupported files omitted: $binaryCount"
    Write-Line ""
    Write-Line "Missing files: $missingCount"
    Write-Line ""
    Write-Line "Read errors: $errorCount"
    Write-Line ""
    Write-Line "---"
    Write-Line ""
    Write-Line "# END OF PROJECT SNAPSHOT"

}
finally {

    # ========================================================
    # CERRAR ARCHIVO CORRECTAMENTE
    # ========================================================

    if ($null -ne $writer) {

        $writer.Flush()
        $writer.Dispose()

    }


    if ($null -ne $fileStream) {

        $fileStream.Dispose()

    }

}

# ============================================================

# FINALIZAR MEDICION DE TIEMPO

# ============================================================

$stopwatch.Stop()

# ============================================================

# CALCULAR TAMAÑO DEL SNAPSHOT

# ============================================================

$sizeMB = [Math]::Round(
(Get-Item $outputFile).Length / 1MB,
2
)

$elapsed = $stopwatch.Elapsed

$elapsedText = "{0:00}:{1:00}:{2:00}" -f `
    [Math]::Floor($elapsed.TotalHours), `    $elapsed.Minutes,`
$elapsed.Seconds

# ============================================================

# MOSTRAR RESULTADO

# ============================================================

Write-Host ""
Write-Host "============================================================"
Write-Host " SNAPSHOT GENERADO CORRECTAMENTE"
Write-Host "============================================================"
Write-Host ""

Write-Host "Archivo:"
Write-Host $outputFile
Write-Host ""

Write-Host "Repositorio:"
Write-Host $repositoryName
Write-Host ""

Write-Host "Branch:"
Write-Host $branch
Write-Host ""

Write-Host "Commit:"
Write-Host $shortCommit
Write-Host ""

Write-Host "Archivos detectados:"
Write-Host $totalFiles
Write-Host ""

Write-Host "Contenido incluido:"
Write-Host $includedCount
Write-Host ""

Write-Host "Archivos omitidos:"
Write-Host $skippedCount
Write-Host ""

Write-Host " Sensibles: $sensitiveCount"
Write-Host " Grandes: $largeCount"
Write-Host " Binarios / otros: $binaryCount"
Write-Host " No encontrados: $missingCount"
Write-Host " Errores de lectura: $errorCount"

Write-Host ""

Write-Host "Tamano final:"
Write-Host "$sizeMB MB"
Write-Host ""

Write-Host "Tiempo total:"
Write-Host $elapsedText
Write-Host ""

Write-Host "Para abrir el snapshot:"
Write-Host ""
Write-Host "code .\PROJECT_SNAPSHOT.md"
Write-Host ""

Write-Host "o:"
Write-Host ""
Write-Host "notepad .\PROJECT_SNAPSHOT.md"
Write-Host ""

Write-Host "============================================================"
Write-Host ""

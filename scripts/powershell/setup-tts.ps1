$ErrorActionPreference = 'Stop'
$root = Join-Path $PSScriptRoot '../../services/tts'
$python = Join-Path $root '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    uv venv --python 3.12.13 (Join-Path $root '.venv')
    if ($LASTEXITCODE) { throw 'Could not create the TTS virtual environment' }
}

$packages = Get-Content -LiteralPath (Join-Path $root 'requirements-lock.txt')
$cuda = $packages | Where-Object { $_ -match '\+cu126$' }
$other = $packages | Where-Object { $_ -notmatch '\+cu126$' }
uv pip install --python $python --no-deps --index-url https://pypi.org/simple $other
if ($LASTEXITCODE) { throw 'TTS dependencies failed to install' }
uv pip install --python $python --no-deps --index-url https://download.pytorch.org/whl/cu126 $cuda
if ($LASTEXITCODE) { throw 'CUDA dependencies failed to install' }
uv pip check --python $python
if ($LASTEXITCODE) { throw 'TTS dependency check failed' }

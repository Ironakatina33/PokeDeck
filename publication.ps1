$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
}
function Ensure-Tool($cmd,$package) {
  if (Get-Command $cmd -ErrorAction SilentlyContinue) { return }
  Write-Host "Installation de $package (WinGet)..."
  if (!(Get-Command winget -ErrorAction SilentlyContinue)) { throw "WinGet absent. Installe $package manuellement, puis relance." }
  & winget install --id $package -e --accept-package-agreements --accept-source-agreements
  Refresh-Path
  if (!(Get-Command $cmd -ErrorAction SilentlyContinue)) { throw "Ferme cette fenetre, puis relance. Si necessaire installe $package manuellement." }
}
try {
  Write-Host 'Publication PokéDeck : GitHub public (code seul) + Cloudflare gratuit.'
  if ((Read-Host 'Continuer ? (O/N)') -notmatch '^[oOyY]$') { exit }
  Ensure-Tool 'git.exe' 'Git.Git'
  Ensure-Tool 'gh.exe' 'GitHub.cli'
  Ensure-Tool 'npx.cmd' 'OpenJS.NodeJS.LTS'
  $py = Get-Command py.exe -ErrorAction SilentlyContinue
  if ($py) { & py -3 -c 'import sys; sys.exit(sys.version_info < (3,10))'; if ($LASTEXITCODE -eq 0) { & py -3 publish.py; if ($LASTEXITCODE -ne 0) { throw 'Publication interrompue. Voir le message ci-dessus.' }; exit } }
  Ensure-Tool 'python.exe' 'Python.Python.3.12'
  & python publish.py
  if ($LASTEXITCODE -ne 0) { throw 'Publication interrompue. Voir le message ci-dessus.' }
} catch { Write-Host $_ -ForegroundColor Red; exit 1 }

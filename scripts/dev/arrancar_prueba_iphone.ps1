# ============================================================
# GAPTO MOBILE 2027
# Fichero: arrancar_prueba_iphone.ps1
# Ruta: scripts/dev/arrancar_prueba_iphone.ps1
# Descripcion: Montaje de la PRUEBA EN iPHONE sobre el laboratorio SINTETICO de rentas (lab_rentas_m3.py), versionado a
#   partir de arrancar_prueba_iphone_v1.2.ps1 de la evidencia 0912M (ACTA_PRUEBA_IPHONE_DES-M3-05_20261210, incidencias
#   de arranque). Lo lanza Moises (o Code cuando Moises lo pida). Pasos: comprobaciones que fallan cerrado -> cluster
#   desechable NUEVO en 127.0.0.1:<5460-5469> arrancado en SU PROPIA VENTANA (un Ctrl+C en la ventana de la API o de
#   Expo ya no para PostgreSQL) -> replay de la cadena a la plantilla -> siembra del laboratorio -> API del laboratorio
#   en <IpLan>:<ApiPort> (ventana propia) -> Expo con el QR (ventana propia). No toca ENV-DEV (5434/8027) ni el
#   mobile/.env del repositorio. El codigo de conexion no se imprime salvo con -MostrarCodigo (laboratorio sintetico).
#   Cambios frente a la v1.2 de la evidencia:
#   - IpLan OBLIGATORIA y comprobada (direccion IPv4 de un adaptador de este PC; ni loopback ni 169.254.*): no hay
#     autodeteccion (la v1.0 eligio 172.18.*, de un adaptador virtual). Sin -IpLan lista las candidatas y para.
#   - PostgreSQL en una ventana aparte; esta espera a que acepte conexiones (pg_isready) con limite.
#   - Replay: rc<>0 se admite SOLO si el log trae «RESULTADO: OK.» y el unico motivo es la falta del JUnit de
#     certificacion (el laboratorio no certifica); cualquier otro fallo para.
#   - $ErrorActionPreference = 'Stop' en todo el script salvo MIENTRAS corre Python ('Continue': en PowerShell 5.1 un
#     aviso de Python por stderr abortaba el script); cada paso comprueba su $LASTEXITCODE.
# Uso (PowerShell):
#   powershell -ExecutionPolicy Bypass -File scripts\dev\arrancar_prueba_iphone.ps1 -Worktree C:\DEV\wt_x -Commit <sha>
#     -IpLan 192.168.0.27 [-PuertoPg 5469] [-ApiPort 8037] [-Head 0356] [-Evidencia C:\DEV\evidencia_iphone] [-MostrarCodigo]
# Parar: Ctrl+C en las ventanas de la API y de Expo; en la de PostgreSQL,
#   & "C:\Program Files\PostgreSQL\17\bin\pg_ctl.exe" stop -D <datos> -m fast -w
#   y mover la carpeta de datos a C:\DEV\_to_delete_\ (no se borra).
# Version: 0.1.0 (F06 cola 10l · arnes del laboratorio del iPhone, N2)
# ============================================================
param(
  [string]$Worktree = '',
  [string]$Commit = '',
  [string]$IpLan = '',
  [int]$PuertoPg = 5469,
  [int]$ApiPort = 8037,
  [string]$Head = '0356',
  [string]$Evidencia = 'C:\DEV\evidencia_iphone',
  [switch]$MostrarCodigo
)
$ErrorActionPreference = 'Stop'

$PgBin = 'C:\Program Files\PostgreSQL\17\bin'
$Bash  = 'C:\Program Files\Git\bin\bash.exe'
$Ev    = Join-Path $Evidencia ('iphone_' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$D     = "C:\DEV\pg_lab_iphone_$PuertoPg"
$Json  = Join-Path $Ev 'lab_m3_iphone.json'

function Stop-Prueba([string]$m) { Write-Host "FALLO: $m" -ForegroundColor Red; exit 2 }
function Test-Escucha([int]$p) { @(Get-NetTCPConnection -State Listen -LocalPort $p -ErrorAction SilentlyContinue).Count -gt 0 }
function Get-IpCandidatas {
  @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
    ForEach-Object { "$($_.IPAddress)  ($($_.InterfaceAlias))" })
}
# Python con 'Continue' (sus avisos por stderr no abortan) y el rc de vuelta; el resto del script sigue en 'Stop'.
function Invoke-Python([string[]]$Argumentos, [string]$Log) {
  $previo = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try { & python @Argumentos *> $Log; return $LASTEXITCODE } finally { $ErrorActionPreference = $previo }
}

# --- 0. Comprobaciones (fallan cerrado)
if ($Worktree -eq '' -or $Commit -eq '') { Stop-Prueba 'faltan -Worktree y -Commit' }
if ($IpLan -eq '') {
  Write-Host 'Indica la IP LAN del PC con -IpLan (no se autodetecta). Direcciones de este PC:'
  Get-IpCandidatas | ForEach-Object { Write-Host "  $_" }
  Stop-Prueba 'falta -IpLan'
}
if (@(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -eq $IpLan }).Count -ne 1 -or
    $IpLan -like '127.*' -or $IpLan -like '169.254.*') {
  Write-Host 'Direcciones de este PC:'; Get-IpCandidatas | ForEach-Object { Write-Host "  $_" }
  Stop-Prueba "$IpLan no es una direccion LAN de este PC"
}
if ($PuertoPg -lt 5460 -or $PuertoPg -gt 5469) { Stop-Prueba 'el puerto de PostgreSQL debe estar entre 5460 y 5469 (desechables)' }
if ($ApiPort -in 8027, 5434) { Stop-Prueba 'puerto reservado a ENV-DEV' }
$headWt = (git -C $Worktree rev-parse HEAD).Trim()
if ($headWt -ne $Commit) { Stop-Prueba "el worktree esta en $headWt y no en $Commit" }
if ((git -C $Worktree status --porcelain) -ne $null) { Stop-Prueba 'el worktree tiene cambios locales' }
foreach ($p in @($PuertoPg, $ApiPort, 8081)) { if (Test-Escucha $p) { Stop-Prueba "el puerto $p ya esta en uso" } }
if (Test-Path $D) { Stop-Prueba "$D ya existe (moverlo a C:\DEV\_to_delete_ antes)" }
New-Item -ItemType Directory -Force $Ev | Out-Null
Write-Host "$Worktree @ $($headWt.Substring(0,7)) · IP LAN $IpLan · evidencia $Ev"

# Sin variables que desvien destinos ni credenciales heredadas (la guarda del laboratorio las rechaza igualmente).
foreach ($v in 'PGHOST','PGHOSTADDR','PGPORT','PGDATABASE','PGSERVICE','PGSERVICEFILE','PGSYSCONFDIR','PGPASSWORD',
               'GAPTO_CLEANROOM_URL','GAPTO_TEST_DATABASE_URL','GAPTO_DEV_TOKEN','GAPTO_SUPABASE_DATABASE_URL') {
  Remove-Item "Env:$v" -ErrorAction SilentlyContinue
}

# --- 1. Cluster desechable nuevo (solo loopback, UTC) en SU PROPIA VENTANA
& "$PgBin\initdb.exe" -D $D -U postgres -A trust -E UTF8 --locale=C *> (Join-Path $Ev '01_initdb.log')
if ($LASTEXITCODE -ne 0) { Stop-Prueba 'initdb' }
$pg = "`$Host.UI.RawUI.WindowTitle = 'GAPTO LAB iPhone - PostgreSQL $PuertoPg (no cerrar hasta terminar)'; " +
      "& '$PgBin\pg_ctl.exe' start -D '$D' -l '$Ev\pg_$PuertoPg.log' -w -t 60 -o '-p $PuertoPg -c listen_addresses=127.0.0.1 -c timezone=UTC'; " +
      "Write-Host 'PostgreSQL en 127.0.0.1:$PuertoPg. Para pararlo: & ''$PgBin\pg_ctl.exe'' stop -D ''$D'' -m fast -w'"
Start-Process powershell -ArgumentList '-NoExit','-Command',$pg | Out-Null
$listo = $false
for ($i = 0; $i -lt 60 -and -not $listo; $i++) {
  & "$PgBin\pg_isready.exe" -h 127.0.0.1 -p $PuertoPg -q
  if ($LASTEXITCODE -eq 0) { $listo = $true } else { Start-Sleep -Seconds 1 }
}
if (-not $listo) { Stop-Prueba "PostgreSQL no acepta conexiones en $PuertoPg (ver la ventana y $Ev\pg_$PuertoPg.log)" }
& "$PgBin\psql.exe" -h 127.0.0.1 -p $PuertoPg -U postgres -d postgres -v ON_ERROR_STOP=1 -qc 'CREATE DATABASE m3_fuente'
if ($LASTEXITCODE -ne 0) { Stop-Prueba 'CREATE DATABASE m3_fuente' }

# --- 2. Replay de la cadena a la plantilla (runner de certificacion del repo; aqui no certifica)
Push-Location $Worktree
try {
  $env:PYTHONIOENCODING = 'utf-8'; $env:PYTHONDONTWRITEBYTECODE = '1'
  $env:GAPTO_CLEANROOM_URL = "postgresql://postgres@127.0.0.1:$PuertoPg/m3_fuente"
  $lg = Join-Path $Ev '02_replay.log'
  $rc = Invoke-Python @('-I', 'scripts/postgres/run_clean_room.py', '--head', $Head) $lg
  Remove-Item Env:GAPTO_CLEANROOM_URL -ErrorAction SilentlyContinue
  if ($rc -ne 0) {
    $okHuellas = Select-String -Path $lg -SimpleMatch 'RESULTADO: OK.' -Quiet
    $soloJunit = Select-String -Path $lg -SimpleMatch 'no se aporto el JUnit' -Quiet
    if ($okHuellas -and $soloJunit) { Write-Host 'replay OK (huellas OK); el veredicto de certificacion no aplica al laboratorio' -ForegroundColor Yellow }
    else { Stop-Prueba "replay rc=$rc (ver 02_replay.log)" }
  }

  # --- 3. Laboratorio sintetico
  $rc = Invoke-Python @('scripts/dev/lab_rentas_m3.py', '--admin-dsn', "host=127.0.0.1 port=$PuertoPg user=postgres dbname=postgres",
                        '--base', 'gapto2027_lab_m3', '--recrear', '--salida', $Json) (Join-Path $Ev '03_siembra.log')
  if ($rc -ne 0) { Stop-Prueba 'siembra del laboratorio (ver 03_siembra.log)' }
} finally { Pop-Location }

# --- 4. API del laboratorio (ventana propia; Ctrl+C la para y borra el codigo de conexion)
$jsonBash = $Json -replace '\\','/'
$flag = if ($MostrarCodigo) { ' --mostrar-codigo' } else { '' }
$api = "Set-Location '$Worktree'; `$Host.UI.RawUI.WindowTitle = 'GAPTO LAB iPhone - API $IpLan`:$ApiPort'; " +
       "& '$Bash' scripts/dev/lab_rentas_m3_arranque.sh '$jsonBash' $IpLan $ApiPort$flag 2>&1 | Tee-Object -FilePath '$Ev\api_lab.log'"
Start-Process powershell -ArgumentList '-NoExit','-Command',$api | Out-Null

# --- 5. Expo (ventana propia, con el QR). Sin token en el entorno: el codigo se pega en «Conectar con tu PC».
$expo = @"
`$ErrorActionPreference = 'Stop'
Remove-Item Env:EXPO_PUBLIC_GAPTO_DEV_TOKEN -ErrorAction SilentlyContinue
Remove-Item Env:EXPO_PUBLIC_API_URL -ErrorAction SilentlyContinue
Remove-Item Env:CI -ErrorAction SilentlyContinue
`$env:EXPO_PUBLIC_GAPTO_API_URL = 'http://$($IpLan):$ApiPort'
`$env:REACT_NATIVE_PACKAGER_HOSTNAME = '$IpLan'
`$Host.UI.RawUI.WindowTitle = 'GAPTO LAB iPhone - Expo (no cerrar hasta terminar la prueba)'
Set-Location '$Worktree\mobile'
Write-Host "Expo · `$(git rev-parse --short HEAD) · API `$env:EXPO_PUBLIC_GAPTO_API_URL"
npx expo start --lan --clear
"@
$expoPs1 = Join-Path $Ev 'expo_ventana.ps1'
Set-Content -Path $expoPs1 -Value $expo -Encoding utf8
Start-Process powershell -ArgumentList '-NoExit','-ExecutionPolicy','Bypass','-File',$expoPs1 | Out-Null

Write-Host ''
Write-Host "Listo. En el iPhone: Expo Go -> escanear el QR de la ventana de Expo (o exp://$($IpLan):8081)."
if ($MostrarCodigo) { Write-Host 'Codigo para «Conectar con tu PC»: en la ventana de la API.' }
else { Write-Host 'Codigo para «Conectar con tu PC»: fichero %LOCALAPPDATA%\gapto-lab-m3\codigo_conexion.txt (no se imprime).' }
Write-Host 'Si Expo Go muestra un bundle antiguo, recargar sin cache (H-IPH-01 del 08-12).'

# Liga ou desliga o Sopha Finger automático (abre sozinho, escondido, quando o Windows inicia).
param([ValidateSet("ligar", "desligar")][string]$Acao = "ligar")
$ErrorActionPreference = "Stop"
$dir = $PSScriptRoot
$nome = "Sopha Finger"
$pyw = Join-Path $dir ".venv\Scripts\pythonw.exe"
$script = Join-Path $dir "sopha_tv.py"
$atalho = Join-Path ([Environment]::GetFolderPath("Startup")) "Sopha Finger.lnk"

function Parar-Rodando {
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*sopha_tv.py*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

if ($Acao -eq "desligar") {
    Unregister-ScheduledTask -TaskName $nome -Confirm:$false -ErrorAction SilentlyContinue
    Remove-Item $atalho -ErrorAction SilentlyContinue
    Parar-Rodando
    Write-Host "Modo automatico DESLIGADO e o Sopha Finger foi fechado."
    exit 0
}

if (-not (Test-Path $pyw)) { Write-Host "Rode primeiro o 1-instalar.bat."; exit 1 }
Parar-Rodando

$ok = $false
try {
    $a = New-ScheduledTaskAction -Execute $pyw -Argument "`"$script`" fundo" -WorkingDirectory $dir
    $t = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
    $t.Delay = "PT30S"   # espera 30 s o Wi-Fi conectar
    $s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
        -StartWhenAvailable -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $nome -Action $a -Trigger $t -Settings $s -Force | Out-Null
    Start-ScheduledTask -TaskName $nome
    $ok = $true
    Write-Host "OK: tarefa agendada '$nome' criada (abre 30 s depois de entrar no Windows)."
} catch {
    # Sem permissão para tarefa agendada: usa a pasta Inicializar do Windows.
    $sh = New-Object -ComObject WScript.Shell
    $lnk = $sh.CreateShortcut($atalho)
    $lnk.TargetPath = $pyw
    $lnk.Arguments = "`"$script`" fundo"
    $lnk.WorkingDirectory = $dir
    $lnk.Save()
    Start-Process -FilePath $pyw -ArgumentList "`"$script`" fundo" -WorkingDirectory $dir -WindowStyle Hidden
    $ok = $true
    Write-Host "OK: atalho criado na pasta Inicializar do Windows."
}
if ($ok) { Write-Host "O Sopha Finger ja esta rodando escondido. O registro fica em sopha.log." }

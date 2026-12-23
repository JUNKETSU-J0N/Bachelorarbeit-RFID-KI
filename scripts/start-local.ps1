param(
    [ValidateSet('frontend', 'backend', 'capture', 'execution')]
    [string]$Application = 'capture',
    [string]$RfidSdkPath
)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
switch ($Application) {
    'frontend' {
        Set-Location (Join-Path $taskRoot 'Angular')
        & npm.cmd start
    }
    'backend' {
        $taskJdk = Get-ChildItem 'C:/Program Files/Eclipse Adoptium/jdk-21*' -Directory -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending | Select-Object -First 1 -ExpandProperty FullName
        if (-not $taskJdk -and $env:JAVA_HOME -and (Test-Path "$env:JAVA_HOME/bin/javac.exe")) {
            $taskJdk = $env:JAVA_HOME
        }
        if (-not $taskJdk) { throw 'Java-21-JDK fehlt. JAVA_HOME auf ein passendes JDK setzen.' }
        $env:JAVA_HOME = $taskJdk
        $env:PATH = "$taskJdk/bin;$env:PATH"
        # Separates lokales Verzeichnis für JVM-Sockets.
        $taskSocketDir = Join-Path $taskRoot '.runtime/sockets'
        New-Item -ItemType Directory -Path $taskSocketDir -Force | Out-Null
        $env:JAVA_TOOL_OPTIONS = ($env:JAVA_TOOL_OPTIONS + ' "-Djdk.net.unixdomain.tmpdir=' + $taskSocketDir + '"').Trim()
        Set-Location (Join-Path $taskRoot 'Quarkus/lager-service')
        if ($RfidSdkPath) {
            if (-not (Test-Path -LiteralPath $RfidSdkPath -PathType Leaf)) { throw 'RFID-DLL nicht gefunden.' }
            & ./mvnw.cmd quarkus:dev "-Drfid.sdk.path=$RfidSdkPath"
        } else {
            & ./mvnw.cmd quarkus:dev
        }
    }
    'capture' {
        Set-Location (Join-Path $taskRoot 'Python/yolo_training')
        & ./.venv/Scripts/python.exe ./main.py ui
    }
    'execution' {
        Set-Location (Join-Path $taskRoot 'Python/yolo_execution')
        & ./.venv/Scripts/python.exe ./main.py
    }
}
exit $LASTEXITCODE

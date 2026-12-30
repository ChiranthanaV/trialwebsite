# Sets a new MySQL root password on this computer. Databases are not changed.
# Follows MySQL's documented method: start the server once with a file that sets the password.
param([string]$ServiceName = 'MySQL80')

function Set-RootPassword($Bin, $ServerArgs, $Port, $Password) {
    $ErrorActionPreference = 'Continue'
    $initFile = Join-Path $env:TEMP ("mysql-" + [guid]::NewGuid().ToString('N') + ".sql")
    $safe = $Password.Replace('\', '\\').Replace("'", "''")
    $server = $null
    $env:MYSQL_PWD = $Password
    try {
        [IO.File]::WriteAllText($initFile, "ALTER USER 'root'@'localhost' IDENTIFIED BY '$safe';`n")
        $arguments = "$ServerArgs --init-file=`"$($initFile.Replace('\', '/'))`" --bind-address=127.0.0.1 --mysqlx=0"
        $server = Start-Process "$Bin\mysqld.exe" -ArgumentList $arguments -PassThru -WindowStyle Hidden
        for ($i = 0; $i -lt 60; $i++) {
            Start-Sleep 1
            & "$Bin\mysql.exe" --no-defaults "-h127.0.0.1" "-P$Port" -uroot -e "SELECT 1" 2>&1 | Out-Null
            if ($LASTEXITCODE -eq 0) {
                & "$Bin\mysqladmin.exe" --no-defaults "-h127.0.0.1" "-P$Port" -uroot shutdown 2>&1 | Out-Null
                Wait-Process -Id $server.Id -Timeout 60 -ErrorAction SilentlyContinue
                return $true
            }
            if ($server.HasExited) { break }
        }
        return $false
    } finally {
        if ($server -and -not $server.HasExited) { taskkill /PID $server.Id /T /F 2>&1 | Out-Null }
        Remove-Item $initFile -Force -ErrorAction SilentlyContinue
        $env:MYSQL_PWD = $null
    }
}

function Read-Plain($Prompt) {
    $secure = Read-Host $Prompt -AsSecureString
    (New-Object Net.NetworkCredential('', $secure)).Password
}

if ($MyInvocation.InvocationName -ne '.') {
    $code = 1
    try {
        $path = (Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Services\$ServiceName" -ErrorAction Stop).ImagePath
        if ($path -notmatch '^"?(?<bin>.+?)\\mysqld(\.exe)?"?\s+--defaults-file="?(?<ini>[^"]+\.ini)"?') { throw "Could not read the MySQL service settings." }
        $bin = $Matches.bin; $ini = $Matches.ini
        $port = 3306
        if ((Get-Content $ini -Raw) -match '(?ms)^\[mysqld\].*?^\s*port\s*=\s*(\d+)') { $port = [int]$Matches[1] }

        Write-Host "Choose a new MySQL root password and write it down..`n"
        while ($true) {
            $first = Read-Plain 'New password (at least 8 characters)'
            if ($first.Length -lt 8) { Write-Host "Too short. Try again.`n"; continue }
            if ($first -cne (Read-Plain 'Type it again')) { Write-Host "The two did not match. Try again.`n"; continue }
            break
        }
        Write-Host "`nMySQL will stop for a moment..."
        try {
            Stop-Service $ServiceName -Force -ErrorAction Stop
            $done = Set-RootPassword $bin "--defaults-file=`"$ini`"" $port $first
        } finally {
            Start-Service $ServiceName
        }
        if ($done) { Write-Host "Done. Your MySQL root password has been changed."; $code = 0 }
        else { Write-Host "The password was not changed. MySQL is running again as before." }
    } catch { Write-Host "Problem: $($_.Exception.Message)" }
    Write-Host "MySQL is now: $((Get-Service $ServiceName -ErrorAction SilentlyContinue).Status)"
    Read-Host 'Press Enter to close this window'
    exit $code
}

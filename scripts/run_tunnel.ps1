<#
.SYNOPSIS
  Hardened Cloudflare Quick Tunnel runner for Scriptify.
  Launched by start_public.bat after the local FastAPI server is confirmed healthy.

.DESCRIPTION
  - Forces stable TCP/IPv4 transport (--protocol http2 --edge-ip-version 4)
  - Auto-copies the trycloudflare.com URL to clipboard on connect
  - Polls tunnel URL /api/v1/health until live (up to 30 s)
  - Auto-reconnects if cloudflared exits unexpectedly while local server is healthy
  - Reports stale cloudflared processes without killing unrelated ones
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$CloudflaredExe
)

$ErrorActionPreference = 'Continue'
$LOCAL_HEALTH = 'http://127.0.0.1:8000/api/v1/health'

function Test-LocalHealth {
    try {
        $r = Invoke-WebRequest -Uri $LOCAL_HEALTH -TimeoutSec 3 -UseBasicParsing -ErrorAction Stop
        return ($r.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Test-TunnelHealth {
    param([string]$TunnelUrl)
    $healthUrl = "$TunnelUrl/api/v1/health"

    # Try direct resolution first
    try {
        $r = Invoke-WebRequest -Uri $healthUrl -TimeoutSec 5 -UseBasicParsing -ErrorAction Stop
        return ($r.StatusCode -eq 200)
    } catch {
        # If DNS fails locally, try resolving via Google DNS and using curl --resolve
        $hostname = ([System.Uri]$TunnelUrl).Host
        try {
            $dns = Resolve-DnsName -Name $hostname -Server '8.8.8.8' -Type A -DnsOnly -ErrorAction Stop
            $ip = ($dns | Where-Object { $_.QueryType -eq 'A' } | Select-Object -First 1).IPAddress
            if ($ip) {
                $curlResult = & curl.exe -s -o NUL -w '%{http_code}' --max-time 8 --resolve "${hostname}:443:${ip}" $healthUrl 2>$null
                return ($curlResult -eq '200')
            }
        } catch {
            # Both methods failed
        }
        return $false
    }
}

function Start-Tunnel {
    # Pre-flight: check for stale cloudflared processes
    $stale = Get-Process -Name 'cloudflared' -ErrorAction SilentlyContinue |
             Where-Object { $_.Id -ne $PID }
    if ($stale) {
        Write-Host "[WARN] Found $($stale.Count) existing cloudflared process(es) (PIDs: $($stale.Id -join ', '))." -ForegroundColor Yellow
        Write-Host "       If tunnel fails, close them manually or run: Stop-Process -Name cloudflared" -ForegroundColor Yellow
    }

    # Pre-flight: verify local server is healthy
    if (-not (Test-LocalHealth)) {
        Write-Host "[ERROR] Local server at $LOCAL_HEALTH is not responding. Cannot start tunnel." -ForegroundColor Red
        return $null
    }
    Write-Host "[OK] Local server healthy — launching cloudflared tunnel..." -ForegroundColor Green

    # Build cloudflared arguments for stable TCP/IPv4 transport
    $cfArgs = @(
        'tunnel',
        '--url', 'http://127.0.0.1:8000',
        '--protocol', 'http2',
        '--edge-ip-version', '4',
        '--no-autoupdate',
        '--ha-connections', '2'
    )

    # Start cloudflared with redirected stderr for async reading
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $CloudflaredExe
    $psi.Arguments = $cfArgs -join ' '
    $psi.UseShellExecute = $false
    $psi.RedirectStandardError = $true
    $psi.RedirectStandardOutput = $true
    $psi.CreateNoWindow = $true

    $proc = [System.Diagnostics.Process]::Start($psi)

    # Use async stderr reading via event handler to avoid blocking
    $stderrLines = [System.Collections.Concurrent.ConcurrentQueue[string]]::new()
    $stderrHandler = Register-ObjectEvent -InputObject $proc -EventName ErrorDataReceived -Action {
        if ($null -ne $EventArgs.Data) {
            $Event.MessageData.Enqueue($EventArgs.Data)
        }
    } -MessageData $stderrLines
    $proc.BeginErrorReadLine()

    # Also drain stdout asynchronously (cloudflared may print there too)
    $stdoutHandler = Register-ObjectEvent -InputObject $proc -EventName OutputDataReceived -Action {
        # silently discard stdout
    }
    $proc.BeginOutputReadLine()

    # Wait for the tunnel URL to appear in stderr output
    $tunnelUrl = $null
    $urlPattern = 'https://[a-zA-Z0-9\-]+\.trycloudflare\.com'
    $deadline = (Get-Date).AddSeconds(45)

    Write-Host "[INFO] Waiting for tunnel URL..." -ForegroundColor Cyan

    while (-not $proc.HasExited -and (Get-Date) -lt $deadline) {
        $line = $null
        if ($stderrLines.TryDequeue([ref]$line)) {
            # Echo cloudflared output
            Write-Host "  cf| $line" -ForegroundColor DarkGray

            # Match tunnel URL
            if (-not $tunnelUrl -and $line -match $urlPattern) {
                $tunnelUrl = $Matches[0]
                # Don't break immediately — drain a few more lines for context
                $drainEnd = (Get-Date).AddSeconds(2)
                while ((Get-Date) -lt $drainEnd) {
                    if ($stderrLines.TryDequeue([ref]$line)) {
                        Write-Host "  cf| $line" -ForegroundColor DarkGray
                    } else {
                        Start-Sleep -Milliseconds 100
                    }
                }
                break
            }
        } else {
            Start-Sleep -Milliseconds 200
        }
    }

    if (-not $tunnelUrl) {
        Write-Host "[ERROR] Could not detect tunnel URL within 45 seconds." -ForegroundColor Red
        Unregister-Event -SubscriptionId $stderrHandler.Id -ErrorAction SilentlyContinue
        Unregister-Event -SubscriptionId $stdoutHandler.Id -ErrorAction SilentlyContinue
        if (-not $proc.HasExited) {
            $proc.Kill()
            $proc.WaitForExit(5000)
        }
        return $null
    }

    # === URL detected — copy to clipboard and announce ===
    Write-Host ""
    Write-Host "================================================================" -ForegroundColor Green
    Write-Host "  TUNNEL URL: $tunnelUrl" -ForegroundColor White -BackgroundColor DarkGreen
    Write-Host "================================================================" -ForegroundColor Green
    Set-Clipboard -Value $tunnelUrl
    Write-Host ""
    Write-Host "[COPIED] URL is already in your clipboard -- just press Ctrl+V in your browser." -ForegroundColor Cyan
    Write-Host "         DO NOT press Ctrl+C in this window!" -ForegroundColor Yellow
    Write-Host ""

    # === Wait for external reachability (up to 30 s) ===
    Write-Host "[INFO] Verifying tunnel is reachable externally..." -ForegroundColor Cyan
    $verified = $false
    for ($i = 0; $i -lt 15; $i++) {
        # Drain any queued cloudflared output while waiting
        while ($stderrLines.TryDequeue([ref]$line)) {
            Write-Host "  cf| $line" -ForegroundColor DarkGray
        }
        if (Test-TunnelHealth $tunnelUrl) {
            $verified = $true
            break
        }
        Start-Sleep -Seconds 2
    }
    if ($verified) {
        Write-Host "[LIVE & VERIFIED] Tunnel is reachable at $tunnelUrl/api/v1/health !" -ForegroundColor Green
    } else {
        Write-Host "[WARN] Tunnel URL assigned but /api/v1/health did not respond within 30 s." -ForegroundColor Yellow
        Write-Host "       The URL may still be reachable — try pasting it in your browser." -ForegroundColor Yellow
    }
    Write-Host ""
    Write-Host "[RUNNING] Tunnel is active. Close this window to stop." -ForegroundColor White

    return @{ Process = $proc; Url = $tunnelUrl; StderrLines = $stderrLines; StderrHandler = $stderrHandler; StdoutHandler = $stdoutHandler }
}

# ===== Main Loop with Auto-Reconnect =====
$reconnectCount = 0
$maxReconnects = 10

while ($true) {
    $result = Start-Tunnel
    if ($null -eq $result) {
        Write-Host "[FATAL] Tunnel failed to start. Exiting." -ForegroundColor Red
        break
    }

    $proc = $result.Process
    $tunnelUrl = $result.Url
    $stderrLines = $result.StderrLines
    $stderrHandler = $result.StderrHandler
    $stdoutHandler = $result.StdoutHandler

    # Non-blocking drain loop: poll the concurrent queue until process exits
    try {
        while (-not $proc.HasExited) {
            $line = $null
            $drained = $false
            while ($stderrLines.TryDequeue([ref]$line)) {
                Write-Host "  cf| $line" -ForegroundColor DarkGray
                $drained = $true
            }
            if (-not $drained) {
                Start-Sleep -Milliseconds 500
            }
        }
        # Drain any remaining buffered lines after exit
        Start-Sleep -Milliseconds 500
        while ($stderrLines.TryDequeue([ref]$line)) {
            Write-Host "  cf| $line" -ForegroundColor DarkGray
        }
    } catch {
        # Process ended or pipe broken — expected
    } finally {
        Unregister-Event -SubscriptionId $stderrHandler.Id -ErrorAction SilentlyContinue
        Unregister-Event -SubscriptionId $stdoutHandler.Id -ErrorAction SilentlyContinue
    }

    $exitCode = $proc.ExitCode
    Write-Host ""
    Write-Host "[INFO] cloudflared exited with code $exitCode" -ForegroundColor Yellow

    # Check if local server is still healthy — if not, user probably shut everything down
    if (-not (Test-LocalHealth)) {
        Write-Host "[INFO] Local server is no longer running. Tunnel session ended." -ForegroundColor Cyan
        break
    }

    # Auto-reconnect guard
    $reconnectCount++
    if ($reconnectCount -ge $maxReconnects) {
        Write-Host "[ERROR] Reached $maxReconnects reconnect attempts. Stopping." -ForegroundColor Red
        break
    }

    Write-Host "[RECONNECT] Local server is still healthy — restarting tunnel in 3 seconds... (attempt $reconnectCount/$maxReconnects)" -ForegroundColor Cyan
    Start-Sleep -Seconds 3
}

Write-Host ""
Write-Host "[DONE] Scriptify public launcher stopped." -ForegroundColor White

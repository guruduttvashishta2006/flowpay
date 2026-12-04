@echo off
echo Stopping PayPulse services on ports 5000 and 8080...
powershell -NoProfile -Command "foreach ($p in @(5000, 8080)) { Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }"
echo Done.

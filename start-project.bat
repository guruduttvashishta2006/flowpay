@echo off
setlocal
echo ===================================================
echo   FlowPay - Starting Payment API + Python GUI
echo ===================================================

set "JAVA_EXE=C:\Program Files\Android\openjdk\jdk-21.0.8\bin\java.exe"
set "API_JAR=d:\summerinternship\deployment-app\target\payment-app-1.0.0.jar"
set "GUI_DIR=d:\summerinternship\containerized-payment-app\python-gui"

netstat -ano | findstr ":8080 " | findstr "LISTENING" >nul
if errorlevel 1 (
    echo [1/2] Starting Spring Boot Payment API on port 8080...
    start "PayPulse-API-8080" /MIN cmd /c ""%JAVA_EXE%" -jar "%API_JAR%""
) else (
    echo [1/2] Payment API already running on port 8080.
)

netstat -ano | findstr ":5000 " | findstr "LISTENING" >nul
if errorlevel 1 (
    echo [2/2] Starting Python Flask GUI on port 5000...
    start "PayPulse-GUI-5000" /MIN cmd /c "cd /d "%GUI_DIR%" && set "PAYMENT_API_BASE_URL=http://localhost:8080" && python app.py"
) else (
    echo [2/2] Python GUI already running on port 5000.
)

echo Waiting for services to become ready...
powershell -NoProfile -Command "for ($i=0; $i -lt 25; $i++) { try { $r1 = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://localhost:8080/api/payments/analytics; $r2 = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://localhost:5000/gui-health; if ($r1.StatusCode -eq 200 -and $r2.StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"

if errorlevel 1 (
    echo Services are still starting up. Try refreshing http://localhost:5000 in a few seconds.
) else (
    echo Ready! Opening http://localhost:5000 in your browser...
    start "" "http://localhost:5000"
)
endlocal

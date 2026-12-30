@echo off
rem Reads, from this computer, the employers whose websites refuse visits from GitHub's servers.
cd /d "%~dp0"
set PYTHONUTF8=1
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% --version >nul 2>nul || (echo Python is not installed. Get it at https://www.python.org/downloads/ and tick "Add python.exe to PATH". & pause & exit /b 1)
echo Preparing (only slow the first time)...
%PY% -m pip install -q --disable-pip-version-check requests beautifulsoup4 playwright || (echo The preparation failed. Check the internet connection. & pause & exit /b 1)
%PY% -m playwright install chromium
echo Reading the employers that GitHub could not read. This can take 20 to 40 minutes. Leave this window open.
%PY% -m pipeline.run --failed
echo.
echo Done. Now open GitHub Desktop, write a short summary, press "Commit to main" and then "Push origin".
echo The website updates about a minute later.
pause

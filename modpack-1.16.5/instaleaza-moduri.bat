@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title Instalez pachetul de moduri 1.16.5 (Forge)

set "URL=https://github.com/ExMarius/MrCrayfishVehicleMod/releases/download/pachet-moduri-1.16.5/pachet-moduri-1.16.5.zip"
set "TMPDIR=%TEMP%\pachet-moduri-1.16.5"
set "DEST=%~1"

echo.
echo  ============================================
echo   Instalez pachetul de moduri 1.16.5 (Forge)
echo  ============================================
echo.

if "%DEST%"=="" set "DEST=%APPDATA%\.minecraft\mods"

echo  Folder moduri: %DEST%
if not exist "%DEST%" mkdir "%DEST%"
echo.

echo  Descarc arhiva cu moduri...
if exist "%TMPDIR%" rmdir /s /q "%TMPDIR%"
mkdir "%TMPDIR%"

where curl >nul 2>nul
if %errorlevel%==0 (
    curl -L --fail --silent --show-error -o "%TMPDIR%\pachet.zip" "%URL%"
) else (
    powershell -NoProfile -Command "Invoke-WebRequest -Uri '%URL%' -OutFile '%TMPDIR%\pachet.zip'"
)

if not exist "%TMPDIR%\pachet.zip" (
    echo.
    echo  Descarcarea a esuat. Verifica internetul si ruleaza din nou.
    echo.
    pause
    exit /b 1
)

echo  Dezarhivez...
powershell -NoProfile -Command "Expand-Archive -Path '%TMPDIR%\pachet.zip' -DestinationPath '%TMPDIR%\extras' -Force"

set "COUNT=0"
for %%F in ("%TMPDIR%\extras\mods\*.jar") do (
    copy /Y "%%F" "%DEST%\" >nul
    set /a COUNT+=1
)

echo.
echo  GATA. Am copiat %COUNT% fisiere .jar in:
echo    %DEST%
echo.
echo  Ce mai ai de facut:
echo    1. Deschide launcherul si alege profilul Forge 1.16.5
echo    2. Porneste jocul
echo.
echo  Nota: tl_skin_cape (pentru skin-uri/cape) il pune launcherul TLauncher,
echo  nu e in arhiva.
echo.
pause

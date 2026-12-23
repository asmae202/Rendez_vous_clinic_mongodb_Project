@echo off
rem Demarre les 3 serveurs MongoDB du projet M115
set "BIN=C:\Program Files\MongoDB\Server\8.0\bin\mongod.exe"
if not exist "%BIN%" goto absent
if not exist C:\data\rs1 mkdir C:\data\rs1
if not exist C:\data\rs2 mkdir C:\data\rs2
if not exist C:\data\rs3 mkdir C:\data\rs3
set "OPT=--replSet rsClinique --wiredTigerCacheSizeGB 0.5"
start "rs1" "%BIN%" %OPT% --port 27018 --dbpath C:\data\rs1
start "rs2" "%BIN%" %OPT% --port 27019 --dbpath C:\data\rs2
start "rs3" "%BIN%" %OPT% --port 27020 --dbpath C:\data\rs3
echo 3 fenetres doivent rester ouvertes. Ne les fermez pas.
pause
exit /b 0
:absent
echo MongoDB 8.0 est introuvable. Installez MongoDB Community Server 8.0.
pause
exit /b 1

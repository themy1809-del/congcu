@echo off
REM Sketch QC – chạy nhanh trên Windows. Lần đầu: cài Python 3.11+ (python.org, tick "Add to PATH").
cd /d %~dp0
if not exist .venv ( python -m venv .venv && .venv\Scripts\pip install -r requirements.txt )
set PKL=%1
set GA=%2
set SEC=%3
if "%PKL%"=="" (
  echo Cach dung: run.bat PKL.xlsx GA.dxf SECTIONS.dxf 30 29 ...
  echo   (DWG: xuat DXF tu AutoCAD bang lenh DXFOUT, hoac pip install ezdwg de doc DWG truc tiep)
  pause & exit /b 1
)
shift & shift & shift
set ARGS=
:loop
if "%1"=="" goto run
set ARGS=%ARGS% --section %1
shift
goto loop
:run
.venv\Scripts\python -m sketchqc --pkl "%PKL%" --ga "%GA%" --sections "%SEC%" %ARGS% --out out
pause

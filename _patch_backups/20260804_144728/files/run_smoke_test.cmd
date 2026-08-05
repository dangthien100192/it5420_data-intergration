@echo off
setlocal
if not exist .venv\Scripts\python.exe (
  echo Chua co .venv. Hay chay: python -m venv .venv
  exit /b 1
)
set ENABLE_MONGO=0
set ENABLE_ELASTIC=0
.venv\Scripts\python.exe scripts\smoke_test_all.py
endlocal

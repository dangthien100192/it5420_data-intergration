@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0rollback_project.ps1" -Target "D:\DT\IT5420-THDL\product-integration-theory" -Backup "%~dp0"
pause

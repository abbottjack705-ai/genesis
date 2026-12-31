@echo off
rem Betfair, prices only. The password is typed here, used once and kept nowhere (BETFAIR_RULES.md)
cd /d "%~dp0"
"%~dp0..\..\tennis-python\Scripts\python.exe" -X utf8 betfair.py signin
pause

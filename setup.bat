@echo off
REM One-time setup on Windows. Double-click or run:  setup.bat
python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo.
echo Setup done. Open the file ".env" and paste ONE API key (see docs\GET_API_KEY.md).
echo Then run:  start.bat

@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt --quiet
python run_batch2.py --seeds 100 --out results2
echo.
echo Done. Send me results2\summary2.json and results2\summary2.png
pause

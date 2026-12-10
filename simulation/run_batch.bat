@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt --quiet
python run_batch.py --seeds 100 --gens 300 --out results
echo.
echo Done. Send me results\summary.json and results\summary_eras.png
pause

@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt --quiet
python run_rot_experiment.py --name swapped --rot 0.03 0.2 0.6
python run_rot_experiment.py --name equal --rot 0.2 0.2 0.2
echo.
echo Done. Send me results_rot_swapped\summary_rot.json and results_rot_equal\summary_rot.json
pause

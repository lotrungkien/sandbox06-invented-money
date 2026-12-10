@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Sandbox 06 - 2D overlay (2560x1440, 24 fps, alpha) ===
python -m pip install --quiet --upgrade pillow numpy
if errorlevel 1 (
  echo Khong cai duoc Pillow/numpy. Kiem tra Python 3.10+ da co trong PATH.
  pause
  exit /b 1
)
python render_overlay.py --workers 60
echo.
echo Xong. PNG trong thu muc frames\ ; file .mov (neu co ffmpeg) nam canh file nay.
pause

@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Sandbox 06 - am thanh nhan vat (48 kHz, 24-bit, stereo) ===
python -m pip install --quiet --upgrade numpy scipy soundfile
if errorlevel 1 (
  echo Khong cai duoc numpy/scipy/soundfile. Kiem tra Python 3.10+ trong PATH.
  pause
  exit /b 1
)
python mix_sfx.py
echo.
echo Xong. File WAV nam trong thu muc out\
pause

@echo off
chcp 65001 >nul
set "DIR=%~dp0"
echo.
echo  IDDAA AI - Kurulum
echo  ------------------------------------------------
echo  Proje: %DIR%

if not exist "%DIR%.venv_work\Scripts\python.exe" (
  echo  [1/3] Sanal ortam olusturuluyor...
  python -m venv "%DIR%.venv_work"
) else (
  echo  [1/3] Sanal ortam mevcut.
)

echo  [2/3] Paketler kontrol ediliyor...
"%DIR%.venv_work\Scripts\python.exe" -m pip install --quiet --upgrade pip
"%DIR%.venv_work\Scripts\python.exe" -m pip install --quiet flask pandas numpy requests beautifulsoup4 scipy scikit-learn joblib openpyxl

echo  [3/3] Masaustu ve Baslat menusu kisayollari olusturuluyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws=New-Object -ComObject WScript.Shell; $desktop=[Environment]::GetFolderPath('Desktop'); $start=[Environment]::GetFolderPath('StartMenu'); $su=[Environment]::GetFolderPath('Startup'); $d=$ws.CreateShortcut((Join-Path $desktop 'IDDAA AI.lnk')); $d.TargetPath='%DIR%baslat.bat'; $d.WorkingDirectory='%DIR%'; $d.IconLocation='%DIR%iddaa_ai.ico,0'; $d.Description='IDDAA AI Piyasa Terminali'; $d.Save(); $m=$ws.CreateShortcut((Join-Path (Join-Path $start 'Programs') 'IDDAA AI.lnk')); $m.TargetPath='%DIR%baslat.bat'; $m.WorkingDirectory='%DIR%'; $m.IconLocation='%DIR%iddaa_ai.ico,0'; $m.Description='IDDAA AI Piyasa Terminali'; $m.Save(); $a=$ws.CreateShortcut((Join-Path $su 'IDDAA AI.lnk')); $a.TargetPath='%DIR%baslat.bat'; $a.WorkingDirectory='%DIR%'; $a.IconLocation='%DIR%iddaa_ai.ico,0'; $a.Description='IDDAA AI otomatik baslatma'; $a.Save()"

echo.
echo  Tamamlandi. Masaustunde "IDDAA AI" ikonu olustu.
echo  Uygulamayi acmak icin ikona cift tiklayin.
echo.
pause

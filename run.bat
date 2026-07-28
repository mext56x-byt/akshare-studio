@echo off
REM ワンクリック起動スクリプト (Windows)
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python 3.10 以上が見つかりません。https://www.python.org からインストールしてください。
  pause
  exit /b 1
)

if not exist ".venv" (
  echo [1/3] 仮想環境を作成しています...
  python -m venv .venv
)
call .venv\Scripts\activate.bat

echo [2/3] 依存ライブラリを確認しています...
python -m pip install --upgrade pip -q
python -m pip install -r requirements.txt -q

if not exist ".env" (
  if exist ".env.example" copy .env.example .env >nul
  echo [!] .env を作成しました。必要な項目を記入してから再実行してください。
)
if not exist "config\config.yaml" (
  copy config\config.example.yaml config\config.yaml >nul
)

echo [3/3] 起動中... ブラウザで http://127.0.0.1:8502 を開いてください
python -m streamlit run app.py --server.port 8502 %*
pause

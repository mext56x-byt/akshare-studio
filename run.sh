#!/usr/bin/env bash
# ワンクリック起動スクリプト (macOS / Linux)
set -e
cd "$(dirname "$0")"

PY=${PYTHON:-python3}
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "[ERROR] Python 3.10 以上が見つかりません。https://www.python.org からインストールしてください。"
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "[1/3] 仮想環境を作成しています..."
  "$PY" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

echo "[2/3] 依存ライブラリを確認しています..."
python -m pip install --upgrade pip -q
python -m pip install -r requirements.txt -q

if [ ! -f ".env" ] && [ -f ".env.example" ]; then
  cp .env.example .env
  echo "[!] .env を作成しました。必要な項目を記入してから再実行してください。"
fi
if [ ! -f "config/config.yaml" ]; then
  cp config/config.example.yaml config/config.yaml
fi

echo "[3/3] 起動中... ブラウザで http://127.0.0.1:8502 を開いてください"
python -m streamlit run app.py --server.port 8502 "$@"

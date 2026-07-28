"""
AKShare Studio - core layer
============================
AKShare (https://github.com/akfamily/akshare) をGUIから扱うためのデータ層。

元リポジトリに足している価値:
  * 1000以上ある関数から「よく使うもの」を日本語ラベル付きカタログ化
  * インストール済みバージョンに実在する関数だけを自動で出し分け（版差で壊れない）
  * ディスクキャッシュ（同じ条件なら再取得しない = 提供元に優しい）
  * 自動リトライ + スロットリング + ローテーションログ
  * CSV / Excel / Parquet への書き出し

License: MIT (元の AKShare も MIT)
"""

from __future__ import annotations

import hashlib
import inspect
import json
import logging
import os
import shutil
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = ROOT / "config" / "config.yaml"
EXAMPLE_CONFIG_PATH = ROOT / "config" / "config.example.yaml"


# --------------------------------------------------------------------------
# 設定 / ログ
# --------------------------------------------------------------------------
def load_config(path: Path | None = None) -> dict[str, Any]:
    path = path or DEFAULT_CONFIG_PATH
    if not path.exists() and EXAMPLE_CONFIG_PATH.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(EXAMPLE_CONFIG_PATH, path)
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_env() -> None:
    env_path = ROOT / ".env"
    if env_path.exists():
        load_dotenv(env_path, override=False)


def setup_logger(config: dict[str, Any]) -> logging.Logger:
    cfg = config.get("logging", {}) or {}
    logger = logging.getLogger("akshare_studio")
    if logger.handlers:
        return logger
    logger.setLevel(getattr(logging, str(cfg.get("level", "INFO")).upper(), logging.INFO))
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    log_file = ROOT / str(cfg.get("file", "logs/akshare_studio.log"))
    log_file.parent.mkdir(parents=True, exist_ok=True)
    fh = RotatingFileHandler(log_file, maxBytes=int(cfg.get("max_bytes_mb", 5)) * 1024 * 1024,
                             backupCount=int(cfg.get("backup_count", 3)), encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    return logger


# --------------------------------------------------------------------------
# データセットカタログ
# --------------------------------------------------------------------------
def _today() -> str:
    return datetime.now().strftime("%Y%m%d")


def _years_ago(n: int) -> str:
    return (datetime.now() - timedelta(days=365 * n)).strftime("%Y%m%d")


@dataclass
class Param:
    name: str
    label: str
    kind: str = "text"           # text / date / select / number
    default: Any = ""
    choices: list[str] = field(default_factory=list)
    help: str = ""


@dataclass
class Dataset:
    key: str
    label: str
    func: str                     # akshare の関数名
    category: str
    description: str = ""
    params: list[Param] = field(default_factory=list)
    date_col: str | None = None   # 時系列として扱う列
    ohlc: tuple[str, str, str, str] | None = None  # 始値/高値/安値/終値の列名


CATALOG: list[Dataset] = [
    # ---------------- 株式 ----------------
    Dataset(
        key="cn_stock_hist", label="中国A株 日足", func="stock_zh_a_hist", category="株式",
        description="上海・深センに上場する銘柄のヒストリカルデータ。銘柄コードは6桁（例: 600519 = 貴州茅台）",
        params=[
            Param("symbol", "銘柄コード", "text", "600519", help="例: 600519 / 000001"),
            Param("period", "足の種類", "select", "daily", ["daily", "weekly", "monthly"]),
            Param("start_date", "開始日", "date", _years_ago(3)),
            Param("end_date", "終了日", "date", _today()),
            Param("adjust", "調整", "select", "qfq", ["", "qfq", "hfq"],
                  help="qfq=前復権（推奨） / hfq=後復権 / 空=無調整"),
        ],
        date_col="日期", ohlc=("开盘", "最高", "最低", "收盘"),
    ),
    Dataset(
        key="us_stock_daily", label="米国株 日足", func="stock_us_daily", category="株式",
        description="米国株のヒストリカルデータ。ティッカーで指定します（例: AAPL, MSFT, NVDA）",
        params=[
            Param("symbol", "ティッカー", "text", "AAPL", help="例: AAPL / MSFT / TSLA"),
            Param("adjust", "調整", "select", "qfq", ["", "qfq"]),
        ],
        date_col="date", ohlc=("open", "high", "low", "close"),
    ),
    Dataset(
        key="hk_stock_hist", label="香港株 日足", func="stock_hk_hist", category="株式",
        description="香港取引所の銘柄。5桁コードで指定します（例: 00700 = テンセント）",
        params=[
            Param("symbol", "銘柄コード", "text", "00700"),
            Param("period", "足の種類", "select", "daily", ["daily", "weekly", "monthly"]),
            Param("start_date", "開始日", "date", _years_ago(3)),
            Param("end_date", "終了日", "date", _today()),
            Param("adjust", "調整", "select", "qfq", ["", "qfq", "hfq"]),
        ],
        date_col="日期", ohlc=("开盘", "最高", "最低", "收盘"),
    ),
    # ---------------- 指数 ----------------
    Dataset(
        key="cn_index_hist", label="中国株価指数 日足", func="index_zh_a_hist", category="指数",
        description="上証総合指数(000001)、深セン成分指数(399001)、CSI300(000300) など",
        params=[
            Param("symbol", "指数コード", "text", "000300"),
            Param("period", "足の種類", "select", "daily", ["daily", "weekly", "monthly"]),
            Param("start_date", "開始日", "date", _years_ago(5)),
            Param("end_date", "終了日", "date", _today()),
        ],
        date_col="日期", ohlc=("开盘", "最高", "最低", "收盘"),
    ),
    # ---------------- ETF / 投資信託 ----------------
    Dataset(
        key="etf_hist", label="ETF 日足", func="fund_etf_hist_em", category="ファンド",
        description="中国市場に上場する ETF のヒストリカルデータ",
        params=[
            Param("symbol", "ETFコード", "text", "510300"),
            Param("period", "足の種類", "select", "daily", ["daily", "weekly", "monthly"]),
            Param("start_date", "開始日", "date", _years_ago(3)),
            Param("end_date", "終了日", "date", _today()),
            Param("adjust", "調整", "select", "qfq", ["", "qfq", "hfq"]),
        ],
        date_col="日期", ohlc=("开盘", "最高", "最低", "收盘"),
    ),
    # ---------------- 債券・金利 ----------------
    Dataset(
        key="bond_zh_us_rate", label="中国・米国 国債利回り", func="bond_zh_us_rate",
        category="債券・金利",
        description="中国と米国の国債利回り（2年・5年・10年・30年）の推移。金利差の比較に便利",
        params=[Param("start_date", "開始日", "date", _years_ago(5))],
        date_col="日期",
    ),
    # ---------------- マクロ経済（日本） ----------------
    Dataset(
        key="jp_cpi", label="日本 CPI（前年比）", func="macro_japan_cpi_yearly", category="マクロ経済",
        description="日本の消費者物価指数の前年同月比", params=[],
    ),
    Dataset(
        key="jp_unemployment", label="日本 失業率", func="macro_japan_unemployment_rate",
        category="マクロ経済", description="日本の完全失業率の推移", params=[],
    ),
    Dataset(
        key="jp_bank_rate", label="日本 政策金利", func="macro_japan_head_bank_rate",
        category="マクロ経済", description="日本銀行の政策金利の推移", params=[],
    ),
    # ---------------- 為替 ----------------
    Dataset(
        key="fx_spot", label="為替レート一覧", func="currency_boc_sina", category="為替",
        description="主要通貨の為替レート",
        params=[
            Param("symbol", "通貨ペア", "text", "美元", help="例: 美元(USD) / 日元(JPY) / 欧元(EUR)"),
            Param("start_date", "開始日", "date", _years_ago(1)),
            Param("end_date", "終了日", "date", _today()),
        ],
    ),
    # ---------------- 先物 ----------------
    Dataset(
        key="futures_main", label="先物 主力限月", func="futures_main_sina", category="先物",
        description="主要先物の連続足",
        params=[
            Param("symbol", "銘柄記号", "text", "AU0", help="例: AU0(金) / CU0(銅) / RB0(鉄筋)"),
            Param("start_date", "開始日", "date", _years_ago(3)),
            Param("end_date", "終了日", "date", _today()),
        ],
        date_col="日期", ohlc=("开盘价", "最高价", "最低价", "收盘价"),
    ),
]

CATEGORIES: list[str] = []
for _d in CATALOG:
    if _d.category not in CATEGORIES:
        CATEGORIES.append(_d.category)


# --------------------------------------------------------------------------
# クライアント
# --------------------------------------------------------------------------
class AkShareNotInstalled(RuntimeError):
    pass


class FetchError(RuntimeError):
    pass


class AkClient:
    def __init__(self, config: dict[str, Any] | None = None, logger: logging.Logger | None = None):
        load_env()
        self.config = config if config is not None else load_config()
        self.log = logger or setup_logger(self.config)

        cache = self.config.get("cache", {}) or {}
        rt = self.config.get("runtime", {}) or {}
        exp = self.config.get("export", {}) or {}

        self.cache_enabled = bool(cache.get("enabled", True))
        self.cache_dir = ROOT / (os.getenv("CACHE_DIR") or cache.get("dir", "cache"))
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = timedelta(hours=float(cache.get("ttl_hours", 12)))

        self.max_retries = int(rt.get("max_retries", 3))
        self.backoff = float(rt.get("retry_backoff_sec", 2.0))
        self.throttle = float(rt.get("throttle_sec", 0.8))

        self.export_dir = ROOT / exp.get("dir", "outputs")
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.csv_encoding = str(exp.get("csv_encoding", "utf-8-sig"))

        self._ak = None

    # -- akshare 本体 --------------------------------------------------------
    @property
    def ak(self):
        if self._ak is None:
            try:
                import akshare as ak
            except ImportError as exc:
                raise AkShareNotInstalled(
                    "akshare が見つかりません。`pip install -r requirements.txt` を実行してください。"
                ) from exc
            self._ak = ak
        return self._ak

    def version(self) -> str:
        try:
            return getattr(self.ak, "__version__", "不明")
        except AkShareNotInstalled:
            return "未インストール"

    def preflight(self) -> tuple[bool, str]:
        lines: list[str] = []
        try:
            v = self.version()
            lines.append(f"✅ akshare {v}")
        except Exception as exc:  # noqa: BLE001
            return False, f"❌ {exc}"

        avail = sum(1 for d in CATALOG if self.has_func(d.func))
        lines.append(f"✅ カタログ {len(CATALOG)} 件中 {avail} 件が利用可能")
        if avail < len(CATALOG):
            missing = [d.label for d in CATALOG if not self.has_func(d.func)]
            lines.append(f"ℹ️ この版で使えないもの: {', '.join(missing)}")
        lines.append(f"✅ キャッシュ: {'有効' if self.cache_enabled else '無効'}（{self.cache_dir}）")
        return True, "\n".join(lines)

    def has_func(self, name: str) -> bool:
        try:
            return callable(getattr(self.ak, name, None))
        except AkShareNotInstalled:
            return False

    def available_datasets(self, category: str | None = None) -> list[Dataset]:
        items = [d for d in CATALOG if self.has_func(d.func)]
        if category:
            items = [d for d in items if d.category == category]
        return items

    # -- 関数検索（版差に強い保険） -------------------------------------------
    def search_functions(self, keyword: str, limit: int = 200) -> list[str]:
        kw = (keyword or "").strip().lower()
        names = [n for n in dir(self.ak)
                 if not n.startswith("_") and callable(getattr(self.ak, n, None))]
        if kw:
            names = [n for n in names if kw in n.lower()]
        return sorted(names)[:limit]

    def function_signature(self, name: str) -> str:
        fn = getattr(self.ak, name, None)
        if not callable(fn):
            return "(関数が見つかりません)"
        try:
            sig = str(inspect.signature(fn))
        except (TypeError, ValueError):
            sig = "(シグネチャを取得できません)"
        doc = (inspect.getdoc(fn) or "").strip()
        return f"{name}{sig}\n\n{doc[:1500]}"

    # -- 取得 ---------------------------------------------------------------
    def _cache_path(self, func: str, params: dict[str, Any]) -> Path:
        key = hashlib.md5(
            json.dumps({"f": func, "p": params}, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()[:16]
        return self.cache_dir / f"{func}_{key}.parquet"

    def fetch(self, func_name: str, params: dict[str, Any],
              use_cache: bool | None = None) -> pd.DataFrame:
        """akshare の関数を呼んで DataFrame を返す。キャッシュ・リトライ付き。"""
        params = {k: v for k, v in (params or {}).items() if v not in ("", None)}
        use_cache = self.cache_enabled if use_cache is None else use_cache
        cp = self._cache_path(func_name, params)

        if use_cache and cp.exists():
            age = datetime.now() - datetime.fromtimestamp(cp.stat().st_mtime)
            if age < self.ttl:
                try:
                    self.log.info("キャッシュ命中: %s (%.1f時間前)", func_name, age.total_seconds() / 3600)
                    return pd.read_parquet(cp)
                except Exception:  # noqa: BLE001
                    pass  # 壊れていたら取り直す

        fn: Callable | None = getattr(self.ak, func_name, None)
        if not callable(fn):
            raise FetchError(
                f"`{func_name}` はインストール済みの akshare に存在しません。\n"
                "「関数を検索」タブで正しい名前を探すか、`pip install -U akshare` を試してください。"
            )

        last_err = ""
        for attempt in range(1, self.max_retries + 1):
            self.log.info("取得 (%d/%d): %s(%s)", attempt, self.max_retries, func_name, params)
            try:
                df = fn(**params)
            except TypeError as exc:
                # 引数名が版で変わっている場合はリトライしても無駄
                raise FetchError(
                    f"引数が合いません: {exc}\n\n"
                    f"この版のシグネチャ:\n{self.function_signature(func_name)}"
                ) from exc
            except Exception as exc:  # noqa: BLE001
                last_err = f"{type(exc).__name__}: {exc}"
                self.log.warning("取得失敗 (試行 %d): %s", attempt, last_err[:300])
            else:
                if isinstance(df, pd.Series):
                    df = df.to_frame()
                if not isinstance(df, pd.DataFrame):
                    raise FetchError(f"表形式のデータではありませんでした: {type(df)}")
                if use_cache:
                    try:
                        df.to_parquet(cp)
                    except Exception as exc:  # noqa: BLE001
                        self.log.debug("キャッシュ保存に失敗: %s", exc)
                if self.throttle > 0:
                    time.sleep(self.throttle)
                return df

            if attempt < self.max_retries:
                time.sleep(self.backoff * (2 ** (attempt - 1)))

        raise FetchError(
            f"データを取得できませんでした（{self.max_retries}回試行）。\n{last_err}\n\n"
            "データ提供元が一時的に不安定な可能性があります。少し待って再実行してください。"
        )

    def clear_cache(self) -> int:
        n = 0
        for p in self.cache_dir.glob("*.parquet"):
            try:
                p.unlink()
                n += 1
            except OSError:
                pass
        return n

    # -- 書き出し -----------------------------------------------------------
    def export(self, df: pd.DataFrame, stem: str, fmt: str = "csv") -> Path:
        self.export_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        if fmt == "xlsx":
            path = self.export_dir / f"{stem}_{ts}.xlsx"
            df.to_excel(path, index=False)
        elif fmt == "parquet":
            path = self.export_dir / f"{stem}_{ts}.parquet"
            df.to_parquet(path, index=False)
        else:
            path = self.export_dir / f"{stem}_{ts}.csv"
            df.to_csv(path, index=False, encoding=self.csv_encoding)
        return path


# --------------------------------------------------------------------------
# 分析ヘルパ
# --------------------------------------------------------------------------
def add_moving_averages(df: pd.DataFrame, close_col: str,
                        windows: list[int]) -> pd.DataFrame:
    out = df.copy()
    for w in windows:
        try:
            out[f"MA{w}"] = out[close_col].rolling(int(w)).mean()
        except Exception:  # noqa: BLE001
            continue
    return out


def summarize(df: pd.DataFrame, close_col: str | None) -> dict[str, Any]:
    """ざっくりした統計を返す。"""
    info: dict[str, Any] = {"行数": len(df), "列数": len(df.columns)}
    if close_col and close_col in df.columns:
        s = pd.to_numeric(df[close_col], errors="coerce").dropna()
        if len(s) >= 2:
            info["最新値"] = round(float(s.iloc[-1]), 4)
            info["期間高値"] = round(float(s.max()), 4)
            info["期間安値"] = round(float(s.min()), 4)
            info["期間騰落率(%)"] = round(float((s.iloc[-1] / s.iloc[0] - 1) * 100), 2)
            ret = s.pct_change().dropna()
            if len(ret) > 1:
                info["年率ボラティリティ(%)"] = round(float(ret.std() * (252 ** 0.5) * 100), 2)
    return info

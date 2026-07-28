"""
AKShare Studio - Streamlit Web UI
==================================
金融データライブラリ AKShare を、コードを書かずに使うダッシュボード。

起動:
    streamlit run app.py   （Windows は run.bat / macOS・Linux は ./run.sh）

License: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import streamlit as st
except ImportError:  # pragma: no cover
    print("streamlit がインストールされていません。`pip install -r requirements.txt` を実行してください。")
    sys.exit(1)

if not st.runtime.exists():
    import subprocess
    print("streamlit 経由で起動し直します...")
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(Path(__file__).resolve())])
    sys.exit(0)

import pandas as pd
import plotly.graph_objects as go

from core import (
    CATALOG,
    CATEGORIES,
    AkClient,
    AkShareNotInstalled,
    Dataset,
    FetchError,
    add_moving_averages,
    load_config,
    setup_logger,
    summarize,
)

ROOT = Path(__file__).resolve().parent
CONFIG = load_config()
LOG = setup_logger(CONFIG)

st.set_page_config(page_title="AKShare Studio", page_icon="📈", layout="wide")


@st.cache_resource
def get_client() -> AkClient:
    return AkClient(CONFIG, LOG)


CLIENT = get_client()
DISP = CONFIG.get("display", {}) or {}
EXP = CONFIG.get("export", {}) or {}


# ---------------------------------------------------------------- helpers
def render_chart(df: pd.DataFrame, ds: Dataset | None, chart_type: str,
                 mas: list[int]) -> None:
    """時系列チャートを描く。OHLC があればローソク足。"""
    if df.empty:
        st.info("データがありません。")
        return

    date_col = ds.date_col if ds and ds.date_col in df.columns else None
    if date_col is None:
        # 日付らしい列を推測する
        for c in df.columns:
            if any(k in str(c).lower() for k in ("date", "日期", "时间", "日付")):
                date_col = c
                break
    if date_col is None:
        st.info("時系列として描ける列が見つかりませんでした。表タブをご覧ください。")
        return

    x = pd.to_datetime(df[date_col], errors="coerce")
    fig = go.Figure()

    ohlc_ok = bool(ds and ds.ohlc and all(c in df.columns for c in ds.ohlc))
    if chart_type == "candlestick" and ohlc_ok:
        o, h, l, c = ds.ohlc  # noqa: E741
        fig.add_trace(go.Candlestick(
            x=x, open=df[o], high=df[h], low=df[l], close=df[c], name="価格",
            increasing_line_color="#e34a4a", decreasing_line_color="#2e9e5b",
        ))
        close_col = c
    else:
        num_cols = [c for c in df.columns
                    if c != date_col and pd.api.types.is_numeric_dtype(df[c])]
        if not num_cols:
            st.info("数値の列が見つかりませんでした。")
            return
        close_col = (ds.ohlc[3] if ohlc_ok else num_cols[0])
        picked = st.multiselect("描画する列", num_cols,
                                default=[close_col] if close_col in num_cols else num_cols[:2])
        for c in picked:
            fig.add_trace(go.Scatter(x=x, y=df[c], mode="lines", name=str(c)))

    if mas and close_col in df.columns:
        ma_df = add_moving_averages(df, close_col, mas)
        for w in mas:
            col = f"MA{w}"
            if col in ma_df.columns:
                fig.add_trace(go.Scatter(x=x, y=ma_df[col], mode="lines",
                                         name=col, line=dict(width=1)))

    fig.update_layout(height=520, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_rangeslider_visible=False, hovermode="x unified",
                      legend=dict(orientation="h", y=1.06))
    st.plotly_chart(fig, use_container_width=True)


def render_result(df: pd.DataFrame, ds: Dataset | None, stem: str) -> None:
    max_rows = int(DISP.get("max_rows", 2000))
    close_col = ds.ohlc[3] if (ds and ds.ohlc and ds.ohlc[3] in df.columns) else None

    info = summarize(df, close_col)
    cols = st.columns(min(len(info), 6) or 1)
    for i, (k, v) in enumerate(list(info.items())[:6]):
        cols[i % len(cols)].metric(k, v)

    t1, t2 = st.tabs(["📈 チャート", "📋 データ"])
    with t1:
        c1, c2 = st.columns([1, 2])
        chart_type = c1.radio("種類", ["candlestick", "line"],
                              index=0 if str(DISP.get("default_chart")) == "candlestick" else 1,
                              horizontal=True, key=f"ct_{stem}")
        mas_default = [int(x) for x in (DISP.get("moving_averages") or [])]
        mas_str = c2.text_input("移動平均（カンマ区切り・空欄で非表示）",
                                value=",".join(str(m) for m in mas_default), key=f"ma_{stem}")
        mas = [int(x) for x in mas_str.replace("，", ",").split(",") if x.strip().isdigit()]
        render_chart(df, ds, chart_type, mas)

    with t2:
        st.caption(f"{len(df)} 行 × {len(df.columns)} 列"
                   + (f"（先頭 {max_rows} 行を表示）" if len(df) > max_rows else ""))
        st.dataframe(df.head(max_rows), use_container_width=True, height=460)

    st.divider()
    c1, c2, c3 = st.columns([1, 1, 3])
    fmt = c1.selectbox("書き出し形式", ["csv", "xlsx", "parquet"],
                       index=["csv", "xlsx", "parquet"].index(
                           str(EXP.get("default_format", "csv"))), key=f"fmt_{stem}")
    if c2.button("保存する", key=f"save_{stem}"):
        try:
            path = CLIENT.export(df, stem, fmt)
            c3.success(f"保存しました: `{path}`")
            with open(path, "rb") as f:
                c3.download_button("ブラウザにダウンロード", f.read(), file_name=path.name,
                                   key=f"dl_{stem}")
        except Exception as exc:  # noqa: BLE001
            c3.error(f"保存に失敗しました: {exc}")


# ---------------------------------------------------------------- sidebar
def sidebar() -> None:
    st.sidebar.title("📈 AKShare Studio")
    st.sidebar.caption(
        "[元リポジトリ: akfamily/akshare](https://github.com/akfamily/akshare)")

    st.sidebar.subheader("🩺 状態")
    try:
        ok, msg = CLIENT.preflight()
        (st.sidebar.success if ok else st.sidebar.warning)(msg)
    except AkShareNotInstalled as exc:
        st.sidebar.error(str(exc))

    st.sidebar.divider()
    st.sidebar.subheader("🗂️ キャッシュ")
    st.sidebar.caption(f"保存先: `{CLIENT.cache_dir}`")
    if st.sidebar.button("キャッシュを削除", use_container_width=True):
        n = CLIENT.clear_cache()
        st.sidebar.success(f"{n} 件削除しました")

    st.sidebar.divider()
    st.sidebar.caption("設定は `config/config.yaml` で変更できます。")


# ---------------------------------------------------------------- tabs
def tab_catalog() -> None:
    st.subheader("📚 データを取得する")
    st.caption("よく使うデータをカタログから選ぶだけ。コードは不要です。")

    category = st.selectbox("カテゴリ", CATEGORIES)
    datasets = CLIENT.available_datasets(category)
    if not datasets:
        st.warning("この版の akshare では、このカテゴリの関数が見つかりませんでした。"
                   "「🔎 関数を検索」タブから直接指定してください。")
        return

    ds = st.selectbox("データセット", datasets, format_func=lambda d: d.label)
    st.info(f"**{ds.label}** — {ds.description}\n\n`akshare.{ds.func}()`")

    values: dict[str, object] = {}
    if ds.params:
        cols = st.columns(min(len(ds.params), 3))
        for i, p in enumerate(ds.params):
            col = cols[i % len(cols)]
            if p.kind == "select":
                choices = p.choices or [""]
                idx = choices.index(p.default) if p.default in choices else 0
                values[p.name] = col.selectbox(p.label, choices, index=idx,
                                               help=p.help or None, key=f"c_{ds.key}_{p.name}")
            elif p.kind == "number":
                values[p.name] = col.number_input(p.label, value=float(p.default or 0),
                                                  help=p.help or None, key=f"c_{ds.key}_{p.name}")
            else:
                values[p.name] = col.text_input(p.label, value=str(p.default),
                                                help=p.help or None, key=f"c_{ds.key}_{p.name}")

    c1, c2 = st.columns([1, 4])
    use_cache = c2.checkbox("キャッシュを使う", value=CLIENT.cache_enabled, key=f"uc_{ds.key}")
    if c1.button("取得する", type="primary", key=f"go_{ds.key}"):
        with st.spinner("取得しています..."):
            try:
                df = CLIENT.fetch(ds.func, values, use_cache=use_cache)
            except FetchError as exc:
                st.error(str(exc))
                return
            except Exception as exc:  # noqa: BLE001
                st.error(f"予期しないエラー: {exc}")
                return
        st.session_state[f"df_{ds.key}"] = df

    df = st.session_state.get(f"df_{ds.key}")
    if df is not None:
        render_result(df, ds, ds.key)


def tab_search() -> None:
    st.subheader("🔎 関数を検索して直接実行")
    st.caption(
        "AKShare には1000以上の関数があります。カタログに無いデータもここから使えます。"
        "バージョン差で関数名が変わっても、ここで探せば対応できます。")

    kw = st.text_input("キーワード", placeholder="例: stock / macro_japan / futures / bond")
    limit = int((CONFIG.get("ui", {}) or {}).get("search_limit", 200))
    try:
        names = CLIENT.search_functions(kw, limit)
    except AkShareNotInstalled as exc:
        st.error(str(exc))
        return

    st.caption(f"{len(names)} 件（最大 {limit} 件表示）")
    if not names:
        st.info("該当する関数がありません。")
        return

    name = st.selectbox("関数", names)
    st.code(CLIENT.function_signature(name), language="python")

    st.markdown("**引数**（`キー=値` を1行に1つ。不要なら空欄）")
    raw = st.text_area("引数", height=110,
                       placeholder="symbol=600519\nperiod=daily\nstart_date=20240101")
    params: dict[str, str] = {}
    for line in (raw or "").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            params[k.strip()] = v.strip()

    if st.button("実行する", type="primary"):
        with st.spinner("取得しています..."):
            try:
                df = CLIENT.fetch(name, params)
            except FetchError as exc:
                st.error(str(exc))
                return
            except Exception as exc:  # noqa: BLE001
                st.error(f"予期しないエラー: {exc}")
                return
        st.session_state["df_search"] = df
        st.session_state["search_name"] = name

    df = st.session_state.get("df_search")
    if df is not None:
        render_result(df, None, st.session_state.get("search_name", "search"))


def tab_compare() -> None:
    st.subheader("⚖️ 複数銘柄を比較する")
    st.caption("同じ期間で複数の銘柄を取得し、開始日=100 に正規化して重ねます。")

    ds_map = {d.key: d for d in CLIENT.available_datasets() if d.ohlc}
    if not ds_map:
        st.warning("比較に使えるデータセットが見つかりませんでした。")
        return

    ds = st.selectbox("データの種類", list(ds_map.values()), format_func=lambda d: d.label)
    symbols_raw = st.text_input("銘柄（カンマ区切り）", value="600519,000001,600036")
    c1, c2 = st.columns(2)
    start = c1.text_input("開始日", value="20230101")
    end = c2.text_input("終了日", value="")

    if st.button("比較する", type="primary"):
        symbols = [s.strip() for s in symbols_raw.replace("，", ",").split(",") if s.strip()]
        if not symbols:
            st.warning("銘柄を入力してください。")
            return

        fig = go.Figure()
        bar = st.progress(0.0)
        errors: list[str] = []
        for i, sym in enumerate(symbols, 1):
            bar.progress(i / len(symbols), text=f"{i}/{len(symbols)} : {sym}")
            params: dict[str, object] = {"symbol": sym}
            for p in ds.params:
                if p.name == "start_date" and start:
                    params["start_date"] = start
                elif p.name == "end_date" and end:
                    params["end_date"] = end
                elif p.name not in ("symbol", "start_date", "end_date"):
                    params[p.name] = p.default
            try:
                df = CLIENT.fetch(ds.func, params)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{sym}: {exc}")
                continue
            close = ds.ohlc[3]
            if close not in df.columns or ds.date_col not in df.columns:
                errors.append(f"{sym}: 想定した列がありません")
                continue
            s = pd.to_numeric(df[close], errors="coerce").dropna()
            if s.empty:
                continue
            norm = s / s.iloc[0] * 100
            fig.add_trace(go.Scatter(x=pd.to_datetime(df[ds.date_col], errors="coerce"),
                                     y=norm, mode="lines", name=sym))
        bar.empty()

        fig.update_layout(height=520, margin=dict(l=10, r=10, t=30, b=10),
                          hovermode="x unified", yaxis_title="開始日=100")
        st.plotly_chart(fig, use_container_width=True)
        for e in errors:
            st.warning(e)


# ---------------------------------------------------------------- main
def main() -> None:
    sidebar()
    st.title("📈 AKShare Studio")
    st.caption("株式・指数・ETF・債券・マクロ経済データを、コードを書かずに取得して可視化する。")

    t1, t2, t3 = st.tabs(["📚 カタログから取得", "⚖️ 銘柄を比較", "🔎 関数を検索"])
    with t1:
        tab_catalog()
    with t2:
        tab_compare()
    with t3:
        tab_search()

    st.divider()
    st.caption(
        "本ツールは [akfamily/akshare](https://github.com/akfamily/akshare)（MIT License）を"
        "利用した非公式GUIです。原作者に深く感謝します。  \n"
        "⚠️ 表示されるデータは情報提供のみを目的としており、投資助言ではありません。"
        "投資判断はご自身の責任で行ってください。データの正確性は保証されません。"
    )


main()

<div align="center">

# 📈 AKShare Studio

**金融データをコードを書かずに取得・可視化・書き出しする日本語ダッシュボード**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![UI](https://img.shields.io/badge/UI-Streamlit-FF4B4B)

［[元リポジトリ: akfamily/akshare](https://github.com/akfamily/akshare)］

<img src="assets/demo.gif" width="760" alt="デモ（assets/demo.gif に差し替えてください）">

</div>

---

## ⚠️ 免責事項

**本ツールが表示するデータは情報提供のみを目的としており、投資助言ではありません。**
データの正確性・完全性・最新性は保証されません。投資判断はご自身の責任で行ってください。
データ提供元の利用規約を確認のうえ、常識的な頻度でご利用ください。

---

## 🤔 これは何？

[AKShare](https://github.com/akfamily/akshare) は、株式・先物・債券・為替・マクロ経済など**1000種類以上の金融データを無料・APIキーなしで取得できる**、非常に強力な Python ライブラリです。

ただし提供されるのは**関数だけ**。実際に使おうとすると、

```python
import akshare as ak
df = ak.stock_zh_a_hist(symbol="600519", period="daily",
                        start_date="20230101", end_date="20241231", adjust="qfq")
```

こういうコードを書ける人しか使えません。しかも、

- **関数が1000個以上あり、どれを使えばいいか分からない**。ドキュメントは中国語中心
- バージョンが上がると関数名や引数がしれっと変わり、コードが動かなくなる
- チャートを描くには matplotlib / plotly を自分で書く必要がある
- 同じデータを何度も取りに行ってしまい、提供元に負荷をかける

**AKShare Studio は、この「関数の山」をカタログとダッシュボードに変えました。**

---

## ✨ 追加した価値

| # | 追加機能 | 内容 |
|---|---------|------|
| 1 | **日本語データカタログ** | よく使うデータセットを日本語ラベル＋説明付きで選択式に |
| 2 | **バージョン差に強い設計** | インストール済みの版に**実在する関数だけ**を自動判定して表示 |
| 3 | **関数検索タブ** | カタログに無いデータも、キーワード検索＋シグネチャ表示から直接実行 |
| 4 | **ローソク足チャート** | Plotly でインタラクティブに描画。移動平均線も指定するだけ |
| 5 | **複数銘柄の比較** | 開始日=100 に正規化して重ね描き。相対パフォーマンスが一目で分かる |
| 6 | **ディスクキャッシュ** | 同じ条件なら再取得しない。提供元に優しく、体感も速い |
| 7 | **自動リトライ + スロットリング** | 提供元が不安定でも指数バックオフで再試行 |
| 8 | **CSV / Excel / Parquet 書き出し** | Excelで文字化けしない `utf-8-sig` が既定 |
| 9 | **統計サマリ** | 期間騰落率・年率ボラティリティ・高値安値を自動計算 |
| 10 | **完全日本語** | README・UI・エラーメッセージすべて日本語 |

---

## 📊 収録データ

| カテゴリ | 内容 |
|---------|------|
| **株式** | 中国A株 / 米国株 / 香港株 の日足・週足・月足 |
| **指数** | 上証総合・深セン成分・CSI300 など |
| **ファンド** | 上場ETFのヒストリカルデータ |
| **債券・金利** | 中国・米国の国債利回り（2年/5年/10年/30年） |
| **マクロ経済** | 日本のCPI・失業率・政策金利 |
| **為替** | 主要通貨の為替レート |
| **先物** | 金・銅・鉄筋などの連続足 |

> **カタログにないデータも使えます。** 「🔎 関数を検索」タブから AKShare の全関数を検索・実行できます。

> **AKShare は中国市場のデータが最も充実しています。** 米国株・日本のマクロ経済も扱えますが、日本株の個別銘柄は対象外です。日本株には別ライブラリの併用をおすすめします。

---

## 🚀 セットアップ

### Windows

1. [Python 3.10以上](https://www.python.org/downloads/) をインストール（**Add Python to PATH** にチェック）
2. リポジトリをダウンロードして展開
3. **`run.bat` をダブルクリック**
4. ブラウザで <http://localhost:8502> が開きます

### macOS / Linux

```bash
git clone https://github.com/<あなたのユーザー名>/akshare-studio.git
cd akshare-studio
chmod +x run.sh
./run.sh
```

**APIキーは不要です。** そのまま使い始められます。

---

## 🖥️ 使い方

### 📚 カタログから取得

1. カテゴリ（株式・指数・マクロ経済…）を選ぶ
2. データセットを選ぶ
3. 銘柄コードや期間を入れて「取得する」

結果は上部に**統計サマリ**（最新値・期間騰落率・年率ボラティリティ）、下に**チャート**と**データ表**が出ます。

### ⚖️ 銘柄を比較

複数の銘柄コードをカンマ区切りで入れると、**開始日を100として正規化**した折れ線を重ねます。「この3銘柄、去年からどっちが伸びた？」が一目で分かります。

```
600519,000001,600036
```

### 🔎 関数を検索

AKShare の全関数をキーワード検索できます。関数を選ぶと**引数のシグネチャとドキュメント**が表示されるので、それを見ながら引数を書いて実行します。

```
symbol=600519
period=daily
start_date=20240101
```

**このタブがあるおかげで、AKShare がバージョンアップして関数名が変わっても対応できます。**

---

## ⚙️ 設定ファイル

`config/config.yaml`（抜粋）

```yaml
cache:
  enabled: true
  ttl_hours: 12        # 日足なら12時間で十分

runtime:
  max_retries: 3
  throttle_sec: 0.8    # ← 大量取得するなら 2.0 くらいに上げる

display:
  default_chart: candlestick
  moving_averages: [5, 25, 75]

export:
  default_format: csv
  csv_encoding: utf-8-sig   # Excelで文字化けしない
```

---

## 🛠 トラブルシューティング

| 症状 | 原因と対処 |
|------|-----------|
| `akshare が見つかりません` | `run.bat` を使うか `pip install -r requirements.txt` |
| データ取得に失敗し続ける | 提供元が一時的に不安定な場合があります。数分待って再実行してください |
| `引数が合いません` と出る | AKShare の版で引数名が変わっています。表示されたシグネチャを見て修正するか、`pip install -U akshare` |
| カタログの一部が表示されない | その関数がインストール済みの版に無いためです。「関数を検索」から探してください |
| 取得が遅い | 2回目以降はキャッシュから返るので高速です。`ttl_hours` を伸ばすとさらに効きます |
| チャートが描けない | 時系列の列を自動判別できていません。「データ」タブで列名を確認してください |
| CSVがExcelで文字化けする | `csv_encoding: utf-8-sig` になっているか確認してください |
| 中国語の列名が読めない | 提供元のデータがそのまま出ています。`开盘`=始値 `最高`=高値 `最低`=安値 `收盘`=終値 `成交量`=出来高 |
| ログを見たい | `logs/akshare_studio.log` |

---

## 📁 ディレクトリ構成

```
akshare-studio/
├── app.py                    # Streamlit UI（エントリポイント）
├── core.py                   # データカタログ / キャッシュ / リトライ / 書き出し
├── requirements.txt
├── .env.example
├── config/
│   ├── config.example.yaml
│   └── config.yaml           # 実設定（.gitignore 済み）
├── cache/                    # 取得データのキャッシュ
├── outputs/                  # CSV / Excel の書き出し先
├── logs/                     # 実行ログ
├── assets/                   # README用のGIF・画像
├── run.bat / run.sh          # ワンクリック起動
├── LICENSE                   # MIT
└── README.md
```

---

## 🙏 謝辞 / クレジット

- **[akfamily/akshare](https://github.com/akfamily/akshare)** — 本ツールの心臓部。MIT License。膨大なデータソースを整備し続けている AKShare チームに深く感謝します。
- **[Streamlit](https://github.com/streamlit/streamlit)** — UI レイヤー。Apache-2.0 License。
- **[Plotly](https://github.com/plotly/plotly.py)** — チャート描画。MIT License。

AKShare Studio は AKShare の**非公式**フロントエンドです。

## 📄 ライセンス

MIT License — 詳細は [LICENSE](./LICENSE) を参照してください。
元の AKShare も MIT License であり、本リポジトリはその条件を尊重しています。

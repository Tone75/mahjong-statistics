# mahjong-statistics

麻雀を題材に、確率モデル・シミュレーション・統計的推測を用いて検証可能な分析を積み重ねる公開リポジトリです。各テーマについて、分析コード・独立検証スクリプト・再現用Notebook・生成データ・図表をセットで公開しています。

## 分析テーマ一覧

| # | テーマ | 主な対象・手法 | 主要結果 | ディレクトリ |
|---|---|---|---|---|
| 00 | 配牌13枚に含まれる字牌枚数 | RiichiEnv 0.4.11（100,000配牌） vs 超幾何分布 | 平均 **2.6729枚**（理論 2.6765枚）／5枚以上 **9.752%**（理論 9.871%） | [studies/00_initial_honor_count](studies/00_initial_honor_count/) |
| 01 | 配牌の字牌とシャンテン数 | 組合せによる厳密計算・10万配牌の再集計・100万配牌の抽選 | 同じ数牌8枚に字牌を足すと、白の暗刻側が近い組合せは94.903% | [studies/01_honor_tiles](studies/01_honor_tiles/) |

※ 今後の分析テーマは `studies/` 配下に連番ディレクトリで追加します。各テーマに固定バージョンの `requirements.txt` を配置し、過去の実験の再現性を維持します。

## ディレクトリ構成

```text
mahjong-statistics/
├── LICENSE
├── README.md
└── studies/
    └── 00_initial_honor_count/
        ├── README.md                    # 実験条件・結果・再現手順の詳細
        ├── requirements.txt             # 固定バージョンの依存パッケージ
        ├── analyze_initial_honors.py    # 10万配牌の生成・集計・図表出力
        ├── verify_reproduction.py       # 厳密有理数検算・全10万行照合
        ├── initial_honor_count.ipynb    # 再現用Jupyter Notebook
        └── results/
            ├── initial_hands.csv.gz     # 全100,000配牌データ（SHA-256検証済み）
            ├── honor_distribution.csv   # 全14区分（0〜13枚）の集計結果
            ├── summary.json             # 実行条件・要約統計量・95% Wilson区間
            ├── honor_distribution.png   # 分布グラフ（PNG）
            └── honor_distribution.svg   # 分布グラフ（SVG）
```

## 再現方法（テーマ00：10万配牌の字牌枚数分析）

Python 3.12 でクリーンな仮想環境を作成し、以下のコマンドだけで100,000配牌の生成から独立検証まで再現できます。

```bash
git clone https://github.com/Tone75/mahjong-statistics.git
cd mahjong-statistics

python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r studies/00_initial_honor_count/requirements.txt

# 10万配牌の再現（公開済み results/ は上書きせず rerun_results/ へ出力）
python studies/00_initial_honor_count/analyze_initial_honors.py \
  --n 100000 \
  --seed-start 20261130 \
  --output studies/00_initial_honor_count/rerun_results

# 独立検算（厳密有理数計算 + 公開済み results/ との全10万行・SHA-256完全一致確認）
python studies/00_initial_honor_count/verify_reproduction.py \
  --reference studies/00_initial_honor_count/results \
  --target studies/00_initial_honor_count/rerun_results
```

公開済みのデータのみを独立検算する場合：

```bash
python studies/00_initial_honor_count/verify_reproduction.py
```

Jupyter Notebook をローカルで再実行する場合：

```bash
python -m pip install jupyter
jupyter notebook studies/00_initial_honor_count/initial_honor_count.ipynb
```

## 主要結果（テーマ00）

![子の初期配牌13枚に含まれる字牌枚数の分布](studies/00_initial_honor_count/results/honor_distribution.png)

| 指標 | 実測（100,000配牌） | 理論値（超幾何分布） |
|---|---:|---:|
| 平均字牌枚数 | **2.6729枚** | 2.6765枚（91/34） |
| 字牌0枚 | 4.246%（4,246回） | 4.257% |
| 字牌2〜3枚 | 53.516%（53,516回） | 53.178% |
| 字牌5枚以上 | **9.752%**（9,752回） | 9.871% |
| 字牌6枚以上 | 2.696%（2,696回） | 2.720% |

- 条件：`RiichiEnv 0.4.11`、`game_mode="4p-red-single"`、親=プレイヤー0、観測対象=子（プレイヤー1）の初期手牌13枚、seed `20261130`〜`20361129`、打牌0回（100,000配牌）。
- 生データ `initial_hands.csv.gz`（`mtime=0`）の SHA-256：`8f2601620c77127dd814581376f13ce5afef698e8483988c39d5b6b2b06fa43f`
- 詳細は [studies/00_initial_honor_count/README.md](studies/00_initial_honor_count/README.md) を参照してください。

## 実行環境・再現確認状況

- 確認環境（Mac）：macOS 26.6.2 (arm64, Apple M5) / Python 3.12.13
- 比較確認環境（Linux）：Linux x86_64 / Python 3.12.14（全10万配牌・全14区分・生CSVのSHA-256一致を確認）
- 固定依存パッケージ：`riichienv==0.4.11`, `numpy==2.3.5`, `matplotlib==3.10.8`
- Notebook確認状況：ローカルのJupyterカーネルで全8コードセルの実行と出力一致を確認済み（Google Colabサービス上での動作確認は未実施）

## ライセンスと依存ライブラリ

- 本リポジトリに含まれる自作コード・Notebook・ドキュメントは [MIT License](LICENSE) のもとで公開しています。
- 依存ライブラリ（`riichienv`：Apache-2.0、`numpy`：BSD-3-Clause、`matplotlib`：Matplotlib License）は本リポジトリに同梱せず、`requirements.txt` 経由でインストールする構成です。各ライブラリのライセンスは配布元の規定に従います。

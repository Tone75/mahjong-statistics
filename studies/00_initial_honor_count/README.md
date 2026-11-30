# 00: 配牌13枚に含まれる字牌枚数（RiichiEnv実測 vs 超幾何分布）

四人麻雀の子の初期配牌13枚に字牌が何枚含まれるかを、超幾何分布の理論値と [RiichiEnv](https://github.com/smly/RiichiEnv) による100,000配牌の実測値で比較した分析です。打牌や対局は行わず、初期配牌の生成のみを対象としています。

## 実験条件と標本定義

| 項目 | 設定 |
|---|---|
| シミュレーター | `riichienv==0.4.11` |
| ゲームモード | `4p-red-single`（四人麻雀・1局） |
| 標本単位 | 親をプレイヤー0に固定し、子のプレイヤー1の初期手牌13枚（`env.get_observation(1).hand`） |
| 配牌数 | `100,000` |
| seed範囲 | `20261130` 〜 `20361129`（1試行ごとに新規環境・新規seedを生成） |
| 行動（打牌・鳴き等） | なし（完走対局数は0） |
| 字牌の定義 | 136牌の物理牌IDのうち `108` 〜 `135`（東・南・西・北・白・發・中 各4枚、計28枚） |

- `reset()` 直後は親が14枚、子が13枚のため、13枚の理論式と揃える目的で子（プレイヤー1）を取得しています。
- 同じ局の4人分の手牌は同じ136枚を分け合うため独立ではありません。1つの新規seedから子1人分だけを採用し、別seedの疑似乱数試行を独立配牌の近似として扱います。

## 理論モデル（超幾何分布）

136枚（字牌28枚・数牌108枚）から非復元抽出で13枚引くときの字牌枚数を X とすると、

$$
P(X=k)=\frac{\binom{28}{k}\binom{108}{13-k}}{\binom{136}{13}} \qquad (k=0,1,\ldots,13)
$$

$$
E[X]=13\times\frac{28}{136}=\frac{91}{34}\approx2.6765, \qquad P(X\geq5)\approx0.0987109
$$

## 主要結果

![子の初期配牌13枚に含まれる字牌枚数の分布](results/honor_distribution.png)

### 枚数別の分布（全14区分は `results/honor_distribution.csv` に収録）

| 字牌枚数 | 観測回数 | 実測割合 | 理論割合 |
|---|---:|---:|---:|
| 0枚 | 4,246 | 4.246% | 4.257% |
| 1枚 | 16,112 | 16.112% | 16.140% |
| 2枚 | 26,972 | 26.972% | 26.956% |
| 3枚 | 26,544 | 26.544% | 26.222% |
| 4枚 | 16,374 | 16.374% | 16.554% |
| 5枚 | 7,056 | 7.056% | 7.151% |
| 6枚 | 2,145 | 2.145% | 2.171% |
| 7枚 | 466 | 0.466% | 0.468% |
| 8枚以上 | 85 | 0.085% | 0.080% |

（8枚以上の内訳：8枚 73回、9枚 10回、10枚 2回、11〜13枚 各0回）

### 主要指標

| 指標 | 実測（100,000配牌） | 理論値 | 個別95% Wilson区間 |
|---|---:|---:|---|
| 平均字牌枚数 | 2.6729枚 | 2.6765枚（91/34） | —（正規近似95%区間: 2.6643〜2.6815枚） |
| 字牌0枚 | 4.246%（4,246回） | 4.257% | 4.123%〜4.373% |
| 字牌2〜3枚 | 53.516%（53,516回） | 53.178% | 53.207%〜53.825% |
| 字牌5枚以上 | 9.752%（9,752回） | 9.871% | 9.570%〜9.937% |
| 字牌6枚以上 | 2.696%（2,696回） | 2.720% | 2.597%〜2.798% |

- 「字牌5枚以上」の個別95% Wilson区間には理論値 9.871% が含まれますが、「字牌2〜3枚」の個別95%区間は理論値 53.178% をわずかに外れています。複数指標を同時に保証する区間ではないため、都合のよいseedを選び直すことはせず、最初に固定した10万配牌の結果をそのまま掲載しています。

## 再現手順

Python 3.12 を推奨します。このディレクトリ（`studies/00_initial_honor_count/`）で以下を実行すると、公開済みの `results/` を上書きせずに `rerun_results/` へ再生成し、全10万行および理論値との完全一致を検証できます。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# 10万配牌の再現（集計CSV・JSON・図・圧縮生CSVを生成）
python analyze_initial_honors.py --n 100000 --seed-start 20261130 --output rerun_results

# 独立検算（有理数計算 + 全10万行・全14区分・SHA-256照合）
python verify_reproduction.py --reference results --target rerun_results
```

公開済みの `results/` 単体を独立検算する場合は以下を実行します。

```bash
python verify_reproduction.py
```

### Jupyter Notebookの実行

```bash
python -m pip install jupyter
jupyter notebook initial_honor_count.ipynb
```

コマンドラインから全セルを一括実行する場合の例：

```bash
python -m pip install jupyter
jupyter nbconvert --to notebook --execute initial_honor_count.ipynb --output /tmp/initial_honor_count_executed.ipynb
```

## 検証済みハッシュと確認環境

生成生データ `results/initial_hands.csv.gz`（gzip `mtime=0`）の SHA-256：

```text
8f2601620c77127dd814581376f13ce5afef698e8483988c39d5b6b2b06fa43f
```

- 動作確認環境：macOS 26.6.2 (arm64, Apple M5) / Python 3.12.13 / `riichienv==0.4.11`, `numpy==2.3.5`, `matplotlib==3.10.8`
- Linux x86_64（Python 3.12.14 / `riichienv==0.4.11`）でも全10万配牌・全14区分・生CSVのSHA-256一致を確認済み
- Google Colabサービス上での動作確認は未実施

## ファイル一覧

| ファイル | 内容 |
|---|---|
| `analyze_initial_honors.py` | 10万配牌の生成・集計・基本検証・図表出力スクリプト |
| `verify_reproduction.py` | `fractions.Fraction` による厳密有理数検算および全10万行・SHA-256照合スクリプト |
| `initial_honor_count.ipynb` | 再現用Jupyter Notebook（出力保存済み） |
| `requirements.txt` | 固定バージョンの依存ライブラリ一覧 |
| `results/initial_hands.csv.gz` | 全100,000配牌の生データ（seed・牌ID 13枚・字牌枚数） |
| `results/honor_distribution.csv` | 字牌0〜13枚（全14区分）の観測回数・実測確率・理論確率・差分 |
| `results/summary.json` | 実験条件・要約統計量・個別95% Wilson区間・検証フラグ |
| `results/honor_distribution.png` | 分布グラフ（PNG） |
| `results/honor_distribution.svg` | 分布グラフ（SVG、フォントアウトライン非埋め込み） |

## 限界と注意点

- 字牌の枚数だけでは配牌の良し悪し（役牌の対子・刻子、面子候補の有無など）や和了率・勝率は判断できません。
- 100,000回は初期配牌の生成数であり、100,000対局のシミュレーションではありません。
- この1指標が理論分布に近いことだけでは、RiichiEnvの全ルール実装や乱数生成器の完全な正しさは証明できません。

## 参考資料

- [RiichiEnv 公式リポジトリ](https://github.com/smly/RiichiEnv)
- [RiichiEnv PyPI ページ（0.4.11）](https://pypi.org/project/riichienv/0.4.11/)
- [RiichiEnv：牌のデータ表現ドキュメント](https://github.com/smly/RiichiEnv/blob/main/docs/DATA_REPRESENTATION.md)
- [statsmodels：二項比率の信頼区間（Wilson区間を含む）](https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.proportion_confint.html)

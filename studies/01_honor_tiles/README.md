# 配牌の字牌とシャンテン数

四人麻雀の子の配牌13枚について、字牌の枚数と重なり方でシャンテン数の分布がどう変わるかを調べます。各手のシャンテン数は、通常形・七対子・国士無双の合法な14枚の和了形までの不足枚数の最小値から1を引いた値です。34種各4枚、赤五は通常の五と同じ種類、同種の5枚目は不可とします。七対子には異なる7種類の対子が必要です。場に出た牌、得点、打牌・鳴きはモデルに含みません。

## 結果

同じ数牌8枚に「東南西北白」（A）または「東南白白白」（B）を足し、シャンテン差を `S(A) - S(B)` と定義しました。負ならA、正ならBがテンパイに近く、0なら同じです。数牌8枚を取る352,025,629,371通りのうち、白の暗刻側が近いのは94.903%、同じは4.055%、字牌5種側が近いのは1.042%です。逆転した全件で字牌5種側の国士無双が、同じ側の通常形と七対子より近くなります。字牌5枚が配られる確率や二つの構成の自然発生率は、この比較の重みには含めません。

全13枚配牌の平均は厳密値3.57967947向聴、前回の10万配牌の再集計で3.57765、新規100万配牌で3.580306です。新規100万配牌の標準誤差は約0.000883向聴。図2点は厳密分布を使用しています。

全分散の公式に基づく群間分散の割合（相関比の二乗）は、字牌枚数で分けると15.36%、重なり方まで含めると37.38%です。各群は厳密分布での出現確率で重み付けしています。

## 再現手順

Python 3.12、C++17コンパイラを用意し、このディレクトリで実行します。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python verify_reproduction.py
```

検証スクリプトは、同梱の配牌CSVのSHA-256・全行の形式・字牌枚数分布を照合し、一時ディレクトリでC++の組合せ計算、シミュレーション100万件、前回配牌10万件の再集計、別方式による字牌5枚の比較を再実行します。続いて `analyze.py` と `figures.py` を実行し、CSV 13件とJSON 1件を同梱の確定結果と比較します。図のバイト一致も確認する場合は、同じ描画環境で `--verify-figure-bytes` を付けて実行します。

確定データから集計と図だけを再生成する場合は、`python analyze.py` と `python figures.py` を順に実行します。ノートブック `honor_tiles.ipynb` は、同じPython環境のJupyterカーネルで開き、このディレクトリで全セルを実行できます。実カーネルでの一括検証は次のコマンドで行えます。実行済みNotebookは上書きしません。

```bash
python -m pip install ipykernel==6.30.1 nbclient==0.10.2
python -c 'import nbformat; from nbclient import NotebookClient; notebook = nbformat.read("honor_tiles.ipynb", as_version=4); NotebookClient(notebook, kernel_name="python3", timeout=120).execute()'
```

### 計算の単位

- `exact.cpp` は萬子・筒子・索子・字牌の区分ごとに、指定の面子数・雀頭数を満たすための不足枚数を事前計算します。通常形の表と七対子・国士無双の計算に必要な特徴が同じ牌姿をまとめ、物理牌の組合せ数を重みに合成します。
- `simulate.cpp --exact-five` は数牌8枚の18,057,546牌姿を直接列挙し、字牌5枚の全6構成・15組の比較を別方式で検算します。
- 新規100万配牌は `std::mt19937_64`、seed `20261206`、部分Fisher–Yatesの非復元抽出です。範囲指定では棄却法で剰余の偏りを防ぎます。
- 前回の配牌は RiichiEnv 0.4.11、seed 20261130〜20361129、親0・子1の初期手牌を1試行につき1件採ったものです。新規標本も前回標本も、完走対局数と打牌数はともに0です。

### 出力

| ファイル | 内容 |
| --- | --- |
| `exact_distribution.csv`, `form_distributions.csv` | 字牌枚数・構成・和了形ごとのシャンテン数の厳密な件数 |
| `paired_h5.csv`, `paired_difference.csv` | 同じ数牌でA・Bを比較。正の差はBがテンパイに近い |
| `exact_five_*.csv` | 直接列挙による分布・差・逆転の件数 |
| `replay_by_*.csv`, `simulation_by_*.csv` | それぞれ前回10万配牌、新規100万配牌の集計 |
| `summary.json`, `by_honor_count.csv`, `five_honor_patterns.csv` | 平均・出現率・分散の比率・標本数・平均の標準誤差 |
| `honor_count.png/svg`, `paired_comparison.png/svg` | 厳密値から描いた字牌枚数別の分布図と対応比較図 |

`ways` は整数、`p_*`、`share_*`、`probability` は0〜1の割合です。標本が0件の区分は平均が空欄です。

## データと参考資料

- 配牌データは [前回の公開固定タグ qiita-00-v2](https://github.com/Tone75/mahjong-statistics/tree/qiita-00-v2/studies/00_initial_honor_count/results) からのものです。配布元ライセンスを `data/LICENSE` に同梱しています。圧縮ファイルのSHA-256は `8f2601620c77127dd814581376f13ce5afef698e8483988c39d5b6b2b06fa43f` です。
- 13枚配牌全体の0〜6向聴の件数は [Rascal「麻雀の数学」第12節](https://web.archive.org/web/20201203061850/http://www10.plala.or.jp/rascalhp/mjmath.htm) と照合しています。
- 和了形までの距離と色ごとの合成式は [「麻雀アルゴリズム」集合漸化式](https://tomohxx.github.io/mahjong-algorithm-book/srf/) を参照してください。

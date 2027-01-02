# Obsidian to Discord Daily Workflow

Obsidianに書き溜めたデイリーログ（Markdown）をローカルで前処理し、Gemini APIで振り返り用に要約したうえで、Discord Webhookへ自動投稿・ファイル整理までを一貫して行うCLIツールです。

日々の学習・作業記録を見返しやすくするとともに、ローカル前処理によるトークン節約・不要情報の除外、およびAPI制限を考慮した安全な段階運用を目的に開発しました。

---

## 主な特徴・設計の工夫

* **ローカル前処理によるトークン節約と情報保護**
  * Unicode絵文字・異体字セレクタ、不要な見出し（`明日やること`、`リンク群`）、水平線（`---`）以降の記述をPython側で事前に除外してからAPIへ送信します。
* **API制限に配慮したバッチ処理**
  * 1回の実行あたり最大10件（`BATCH_SIZE = 10`）に制限することで、Gemini APIの無料枠制限・503エラー・Discordの連投制限を回避しつつ、人間が確認しながら振り返れるペースを保っています。
* **安全な途中再開性**
  * Discordへの投稿成功後にのみ対象ファイルを移動する設計のため、通信エラー等で中断しても未処理ファイルは元フォルダに残り、再実行するだけで続きから再開できます。
* **シンプルさと保守性の優先**
  * 過度な自動リトライ機構などは組み込まず、コードの可読性と運用時の分かりやすさを重視しています。
* **処理実績目安**
  * 10件あたり約1分30秒（1件あたり約9秒：要約生成・Discord投稿・ファイル移動まで含む）

---

## 動作環境

* **OS**：Windows
* **言語**：Python 3.12（`venv` 推奨）
* **外部連携・ライブラリ**：
  * Gemini API（`google-genai` / `gemini-3.5-flash-lite`）
  * Discord Webhook

---

## ディレクトリ構成

```text
daily_workflow/
├─ Obsidian_to_discord.py   # 本体スクリプト
├─ requirements.txt         # 依存パッケージ
├─ .env.example             # 環境変数のダミー
├─ .gitignore
├─ LICENSE
├─ README.md
└─ docs/                    # 要件定義・機能仕様書など
   ├─ requirements.md
   ├─functional_spec.md
   └─discord_output.png
```

---

## セットアップ手順

### 1. リポジトリの取得と仮想環境の作成

```powershell
git clone <リポジトリURL>
cd daily_workflow

python -m venv .venv
.venv\Scripts\activate
```

### 2. 依存パッケージのインストール

```powershell
pip install -r requirements.txt
```

### 3. 環境変数の設定

`.env.example` をコピーして `.env` を作成し、ご自身の環境に合わせて値を設定してください（`.env` は `.gitignore` によりGit管理から除外されています）。

```powershell
copy .env.example .env
```

`.env` に設定する項目：
* Gemini APIキー
* Discord Webhook URL
* 未投稿のデイリーログ（`YYYY-MM-DD.md`）を格納しているフォルダパス

※実際の変数名は `.env.example` の定義に従ってください。

---

## 使い方

仮想環境を有効化した状態で、以下のコマンドを実行します。

```powershell
python Obsidian_to_discord.py
```

### 実行時の流れ
1. 指定フォルダ直下の `YYYY-MM-DD.md` を古い順に最大10件取得
2. ローカル前処理（装飾・不要セクションの除外、空ファイルのスキップ）
3. Gemini APIでフォーマット統一された振り返り要約を生成（末尾に `## 今日をひとことで` を付与）
4. Discord Webhookへ投稿（2,000文字超過時は末尾を省略）
5. 投稿成功したファイルのみ、`YYYY_MM_daily_logs/` フォルダへ自動移動（未作成時は自動生成）

### 投稿された画面例
![Discord投稿例](docs/discord_output.png)

---

## ドキュメント

詳細な処理フロー、前処理ルール、エラーハンドリング方針については [`functional_spec.md`](./functional_spec.md) を参照してください。

---

## 今後の拡張・応用（Future Work）

本ツールで蓄積・構造化されたMarkdownログは、今後以下のツール開発への転用を想定しています。

* **自分辞書ナビゲーター（`jemi-navigator`）**
  * 本格的なRAG（ベクトルDB）に依存せず、Pythonによる検索・絞り込みと軽量LLMを組み合わせて、過去のログやメモから必要な情報だけを案内するブラウザツール（Flask + HTML/CSS/JS構成）。
* **中小企業向けマニュアルナビへの応用（DX推進）**
  * Markdownを更新するだけで保守できる低コスト構成を活かし、属人化した社内手順書や新人教育マニュアルの検索・案内ツールへ横展開する構想。

詳細な設計・構想は [rainaseed-ai/ai-architecture-blueprints](https://github.com/rainaseed-ai/ai-architecture-blueprints) にまとめています。

---

## スコープ外

* 定期実行スケジューリング（Windowsタスクスケジューラ等での自動化は別途運用）
* Discord上での双方向コマンド応答
* 複数ユーザー・マルチチャンネル管理

---

## ライセンス

詳細は [`LICENSE`](./LICENSE) を参照してください。
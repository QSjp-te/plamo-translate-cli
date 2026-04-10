# plamo-translate-cli

`plamo-translate-cli`は、PLaMo-2-translateモデルをローカルで実行して翻訳を行うためのCLIツールです。特にmacOS（Apple Silicon）上での動作がMLXフレームワークによって最適化されています。

## プロジェクト概要

- **目的**: 高品質な多言語翻訳をローカル環境で提供する。
- **アーキテクチャ**: MCP (Model Context Protocol) を基盤としたサーバー・クライアント構成。
  - **サーバー**: `FastMCP`を使用し、モデルのロードと推論を管理。
  - **クライアント**: サーバーと通信して翻訳を実行するCLIインターフェース。
- **主要技術**:
  - **Python**: 3.10以上
  - **MLX**: Apple Silicon搭載Macでの推論加速。
  - **MCP (Model Context Protocol)**: ツール間の連携とサーバー・クライアント通信。
  - **uv**: パッケージ管理および開発環境構築。

## 開発環境のセットアップと実行

### 依存関係のインストール

`uv`を使用して環境を構築します。Linux (WSL2) では `llama-cpp-python` が使用されます。

```sh
# 依存関係の同期
uv sync

# 仮想環境の有効化
source .venv/bin/activate
```

### 主要なコマンド

- **翻訳の実行（Linux / llama-cpp）**:
  GGUFモデルのパスを環境変数または `-m` 引数で指定してください。
  直接翻訳エンジンを使用するため、MCPサーバーの起動は不要です。
  ```sh
  # 引数で指定する場合
  cat file.txt | plamo-translate -m ~/path/to/model.gguf > file.ja.txt

  # 環境変数で指定する場合
  export PLAMO_TRANSLATE_CLI_MODEL_NAME=~/path/to/model.gguf
  cat file.txt | plamo-translate > file.ja.txt
  ```
- **バッチ翻訳（一括処理）**:
  ディレクトリ内のファイルを再帰的に探索して翻訳します。
  ```sh
  # サフィックスモード (README.md -> README.ja.md)
  plamo-translate batch -d ./docs -p "*.md" -m model.gguf

  # ディレクトリモード (docs/README.md -> docs/ja/README.md)
  plamo-translate batch -d ./docs -p "*.md" --output-mode directory -m model.gguf
  ```
- **翻訳の実行（macOS / mlx）**:
  ```sh
  plamo-translate
  ```
- **MCPサーバーの起動**:
  ```sh
  plamo-translate server
  ```
- **Claude Desktop用の設定表示**:
  ```sh
  plamo-translate show-claude-config
  ```

## 開発とテスト

### テストの実行

`pytest`を使用してテストを実行します。テストにはモデルのロードが含まれるため、適切な環境（macOS等）が必要です。

```sh
pytest tests/
```

### コーディング規約

- **Lint/Format**: `ruff`を使用しています。
  - 設定は`pyproject.toml`の`[tool.ruff]`セクションにあります（行長120文字）。
- **型ヒント**: コード全体で型ヒントを積極的に使用しています。

## 構成と設定

以下の環境変数で動作をカスタマイズできます：

- `PLAMO_TRANSLATE_CLI_SERVER_START_PORT`: サーバーの開始ポート番号。
- `PLAMO_TRANSLATE_CLI_MODEL_NAME`: 使用するモデル名（デフォルトは`mlx-community/plamo-2-translate`）。
- `PLAMO_TRANSLATE_CLI_TEMP`, `PLAMO_TRANSLATE_CLI_TOP_P`など: 推論パラメータの調整。
- `PLAMO_TRANSLATE_CHUNK_SIZE`: チャンク分割時の文字数上限（デフォルト 8000）。
- `PLAMO_MAX_TOKENS`: コンテキスト長（n_ctx）の設定。

## プロジェクト構造

- `src/plamo_translate/main.py`: CLIのエントリーポイントとコマンドハンドリング。
- `src/plamo_translate/servers/`: 各種バックエンド（現在は`mlx`）のサーバー実装。
- `src/plamo_translate/clients/`: MCPクライアントの実装。
- `src/plamo_translate/assets/`: チャットテンプレート（Jinja2）などのリソース。
- `tests/`: 統合テスト。

- コードの変更は可能な限り影響が小さくなるように行う。
- インデントが正しいか注意する。
- main にロジックを詰め込まないで見通しをよくする。

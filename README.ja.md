# plamo-translate-cli

plamo-2-translateモデルを使用した翻訳のためのコマンドラインインターフェース。ローカル環境での実行に対応しています。

## 特徴

- 日本語、英語、中国語、韓国語など16言語以上間でのテキスト翻訳が可能
- スクリプトやワークフローへの組み込みが容易なシンプルなコマンドラインインターフェース
- 各種サーバーバックエンドに対応（MLX、将来的にはOllamaおよびvLLMにも対応予定）
  - 現在はApple Silicon搭載のmacOS環境でMLXフレームワークを使用した最適化版を提供

## インストール方法

### macOS向け

#### Python>=3.13の場合

問題の原因は、現在PyPIで配布されているsentencepieceパッケージ（最新バージョン: 0.2.0）がPython 3.13以上およびCMake 4.0以上と互換性がないためです。
このため、このCLIツールパッケージの依存関係としてsentencepieceをインストールしようとすると、ビルド時にエラーが発生します。

ただし、sentencepieceのGitHubメインブランチにおける最新コミットでは、Python 3.13およびCMake 4.0以上への対応が完了しています（ただしまだリリースは行われていません）。
したがって、Python 3.13環境でsentencepieceをインストールする場合は、まずGitHubリポジトリから直接sentencepieceをインストールする必要があります。
**この手順は、sentencepieceの次期バージョンがリリースされれば不要になる見込みです。**

```sh
brew install cmake
pip install git+https://github.com/google/sentencepiece.git@2734490#subdirectory=python
pip install plamo-translate-cli
```

#### Python<3.13の場合

```sh
pip install plamo-translate-cli
```

## 開発環境

```sh
uv sync
source .venv/bin/activate
```

## 動作要件

- Python 3.9以上
  - 一般的な依存パッケージ:
    - mcp[cli]
    - numba
  - macOS環境では:
    - mlx-lm

## 使用方法

### 基本操作

`--from`および`--to`オプションを指定することで、入力言語と出力言語を指定できます。
これらのオプションを指定しない場合、入力/出力言語は英語または日本語から自動的に選択されます。

#### 対話モード

```sh
$ plamo-translate
モデルの読み込み中...完了！
対話モードが有効になりました。以下に入力してください（Ctrl+Dで終了）。
> こんにちは、お元気ですか？
Hello, how are you?
> 「お腹空いた〜何食べたい？」「私はうなぎが食べたい！」
"I'm hungry! What do you want to eat?" "I want eel!"
> You translate ambiguous expressions in Japanese into English very well.
あなたは日本語の曖昧な表現を英語に翻訳するのがとても上手です。
```

#### Pipe mode

```sh
$ cat file.txt | plamo-translate
インターネットの仮想世界では目覚ましい技術的進歩が見られています。一方、現実世界にはいまだに技術の導入が進んでいない分野が数多く存在し、非効率な手作業や危険な作業が依然として人間の手によって行われているのが現状です。この状況は、従来の技術が現実世界の動的な変化や多様な環境に適応することに困難を抱えてきたことに起因しています。

PFN's core strengths lie in machine learning and deep learning technologies, which demonstrate exceptional flexibility in handling uncertainty and have the potential to create significant impact in the real world. For example, by applying deep learning technologies to robots that excel at repetitive tasks, we can enable them to make more human-like flexible judgments and perform complex tasks.

現実世界において意義あるインパクトを生み出すためには、最先端技術と研究の応用領域の限界を押し広げ、技術革新によって具体的な変化を生み出せる領域に取り組むことが不可欠です。これらの目的のために、PFNは多様な専門分野を持つ卓越した才能を持つ専門家チームを編成しています。
```

#### Server mode

First, launch the server:

```sh
$ plamo-translate server
```

次に、クライアントモードで使用します：

```sh
$ plamo-translate --input '家計は火の車だ'
Our household is in financial trouble.
```

サーバーと連携した対話モードも使用可能です：

```sh
$ plamo-translate
モデルの読み込み中…完了！
インタラクティブモードが有効になりました。以下に入力してください（終了するにはCtrl+Dを押してください）。
> 家計は火の車だ
私たちの家計は財政的に困っている。
```

It can skip the loading time of the model, so it is useful when you want to use this tool frequently.

### Using from MCP Client

### Using from MCP Client

The `plamo-translate server` command starts an MCP (Model Context Protocol) server. This allows `plamo-translate` to be used as a tool in other applications that support MCP, such as Claude Desktop.

Here, we introduce how to use `plamo-translate` with Claude Desktop, which is a popular MCP client.

1.  `plamo-translate` サーバーを起動します:
    ```sh
    plamo-translate server
    ```
2. 新しいターミナルウィンドウを開き、以下のコマンドを実行してClaude Desktop用のMCP設定を表示します：
    ```sh
    plamo-translate show-claude-config
    ```
    すると、JSON形式で以下のような設定内容が表示されます：
    ```json
    {
      "mcpServers": {
        "plamo-translate": {
          "command": "/Users/shunta/.linuxbrew/bin/npx",
          "args": [
            "-y",
            "mcp-remote",
            "http://localhost:8000/mcp",
            "--allow-http",
            "--transport",
            "http-only"
          ],
          "env": {
            "PATH": "[現在の環境変数PATHと同じ文字列]",
          }
        }
      }
    }
    ```
3.  Copy the outputted configuration.
4.  Paste this configuration into your Claude Desktop's MCP configuration file (on macOS, this is typically located at `~/Library/Application Support/Claude/claude_desktop_config.json`).

一度設定すれば、`plamo-translate`はClaude Desktopから直接使用

#### モデル重みの精度設定

`--precision`オプションを指定することで、モデル重みの精度レベルを設定できます。

```sh
$ plamo-translate server --precision 8bit
```
## 対応言語

- 日本語
- 日本語（やさしい表現）
- 英語

### 実験的にサポートされている言語

- 中国語
- 台湾語
- 韓国語
- アラビア語
- イタリア語
- インドネシア語
- オランダ語
- スペイン語
- タイ語
- ドイツ語
- フランス語
- ベトナム語
- ロシア語

## サーバーバックエンド

- mlx: Apple Silicon搭載のmacOS向けに最適化されています（macOSではデフォルト設定）

## オプション

- --input TEXT 翻訳対象の入力テキスト
- --from TEXT 翻訳元の言語（デフォルト：英語）
- --to TEXT 翻訳先言語（デフォルト: 日本語）
- --precision モデル重みの精度を指定。選択可能値: [4bit, 8bit, bf16]（デフォルト: 4bit）

## 設定

以下のパラメータは環境変数を使用して設定可能です:

- `PLAMO_TRANSLATE_CLI_SERVER_START_PORT`: サーバーの開始ポート番号を指定
- `PLAMO_TRANSLATE_CLI_SERVER_END_PORT`: サーバーの終了ポート番号を指定
- `PLAMO_TRANSLATE_CLI_TEMP`: テキスト生成時の温度パラメータを設定
- `PLAMO_TRANSLATE_CLI_TOP_P`: top-pサンプリング確率を設定
- `PLAMO_TRANSLATE_CLI_TOP_K`: top-kサンプリング数を設定
- `PLAMO_TRANSLATE_CLI_REPETITION_PENALTY`: 繰り返しペナルティを設定
- `PLAMO_TRANSLATE_CLI_REPETITION_CONTEXT_SIZE`: 繰り返しペナルティのコンテキストサイズを設定

## デプロイ

```sh
bash scripts/deploy.sh
```

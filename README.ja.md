# plamo-translate-cli

plamo-2-translateモデルを使用した翻訳のためのコマンドラインインターフェース。ローカル環境での実行に対応しています。

## 機能概要

- 日本語、英語、中国語、韓国語など16言語以上間でのテキスト翻訳が可能
- スクリプトやワークフローに容易に組み込めるシンプルなコマンドラインインターフェース
- 各種サーバーバックエンドに対応（MLXベース、将来的にはOllamaおよびvLLMへの対応を予定）
  - 現在はmacOSのApple Silicon環境向けにMLXフレームワークを最適化して実装

## インストール方法

### macOS向け

#### Python>=3.13の場合

問題の原因は、現在PyPIで配布されているsentencepieceパッケージ（最新バージョン: 0.2.0）がPython 3.13以上およびCMake 4.0以上と互換性がないためです。
このため、このCLIツールパッケージの依存関係としてsentencepieceをインストールしようとすると、ビルド時にエラーが発生します。

ただし、sentencepieceのGitHubメインブランチにおける最新コミットでは、Python 3.13およびCMake 4.0以上への対応が完了しています（ただしまだリリースは行われていません）。
したがって、Python 3.13環境でsentencepieceをインストールする場合は、まずGitHubリポジトリから直接sentencepieceをインストールする必要があります。
**次回バージョンのsentencepieceがリリースされれば、この手順は不要になる見込みです。**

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
  - 共通依存ライブラリ:
    - mcp[cli]
    - numba
  - macOS環境では:
    - mlx-lm

## 使用方法

### 基本操作

`--from`および`--to`オプションを指定することで、入力言語と出力言語を個別に設定できます。
これらのオプションを指定しない場合、入力/出力言語は英語または日本語から自動的に選択されます。

#### 対話モード

```sh
$ plamo-translate
モデルの読み込み中...完了！
対話モードが有効になりました。以下に入力してください（Ctrl+Dで終了）。
> こんにちは、お元気ですか？
Hello, how are you?
> 「お腹減った〜何食べたい？」「私はうなぎ！」
"I'm hungry! What do you want to eat?" "I want eel!"
> あなたは日本語の曖昧な表現を英語に翻訳するのが非常に上手です。
あなたは日本語の曖昧な表現を英語に翻訳するのがとても上手です。
```

#### パイプモード

```sh
$ cat file.txt | plamo-translate
インターネット上の仮想世界は著しい技術的進歩を遂げています。一方、現実世界にはまだまだ技術の導入が進んでいない分野が数多く存在し、非効率な手作業や危険な作業の多くが依然として人的介入を必要としています。この状況は、従来の技術が現実世界の動的な変化や多様な環境に適応することに困難を抱えてきたことに起因しています。

PFNの中核的な強みは、機械学習および深層学習技術にあり、これらは不確実性への対応において卓越した柔軟性を示し、現実世界に大きな変革をもたらす可能性を秘めています。例えば、反復作業に優れたロボットに深層学習技術を適用することで、より人間らしい柔軟な判断が可能となり、複雑な作業も遂行

現実世界に有意義な変革をもたらすためには、最先端技術の限界を押し広げ、技術革新によって具体的な変化を生み出せる研究応用領域を模索することが不可欠です。これらの目的のため、PFNは多様な専門分野を持つ卓越した人材チームを編成しています。
```

#### サーバーモード

まずサーバーを起動します:

```sh
$ plamo-translate server
```

その後、クライアントモードで使用します:

```sh
$ plamo-translate --input '家計は火の車だ'
Our household is in financial trouble.
```

サーバーを使用した対話モードも利用可能です:

```sh
$ plamo-translate
モデルの読み込み中...完了！
対話モードが有効になりました。以下に入力してください（Ctrl+Dで終了）。
> 家計は火の車だ
Our household is in financial trouble.
```

モデルの読み込み時間を省略できるため、頻繁にこのツールを使用する場合に便利です。

### MCPクライアントからの利用

`plamo-translate server`コマンドを実行すると、MCP（Model Context Protocol）サーバーが起動します。これにより、Claude Desktopなど、MCPをサポートする他のアプリケーション内で`plamo-translate`をツールとして利用可能になります。

ここでは、人気の高いMCPクライアントであるClaude Desktopで`plamo-translate`を使用する方法を紹介します。

1. `plamo-translate`サーバーを起動します:
    ```sh
    plamo-translate server
    ```
2. 別のターミナルで、以下のコマンドを実行してClaude Desktop用のMCP設定を表示します:
    ```sh
    plamo-translate show-claude-config
    ```
    すると、以下のようにJSON形式で設定が表示されます:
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
            "PATH": "[現在のPATH環境変数と同じ文字列]",
          }
        }
      }
    }
    ```
3. 表示された設定内容をコピーします。
4. この設定をClaude DesktopのMCP設定ファイル（macOSの場合、通常は`~/Library/Application Support/Claude/claude_desktop_config.json`に配置）に貼り付けます。

設定が完了すると、Claude Desktopから直接`plamo-translate`を使用

#### モデル重みの精度選択

`--precision`オプションを指定することで、モデル重みの精度レベルを選択できます。

```sh
$ plamo-translate server --precision 8bit
```
## 対応言語一覧

- 日本語
- 日本語（簡易版）
- 英語

### 実験的に対応中の言語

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

- mlx: macOSのApple Silicon環境向けに最適化済み（macOSではデフォルト設定）

## オプション設定

- `--input TEXT`: 翻訳対象の入力テキストを指定
- `--from TEXT`: 翻訳時の入力言語を指定（デフォルト: 英語）
- `--to TEXT`: 翻訳時の出力言語を指定（デフォルト: 日本語）
- `--precision`: 使用するモデル重みの精度レベルを選択。[4bit, 8bit, bf16]から選択可能（デフォルト: 4bit）

## 設定パラメータ

以下の環境変数を使用することで、以下のパラメータをカスタマイズできます:

- `PLAMO_TRANSLATE_CLI_SERVER_START_PORT`: サーバーの開始ポート番号を指定
- `PLAMO_TRANSLATE_CLI_SERVER_END_PORT`: サーバーの終了ポート番号を指定
- `PLAMO_TRANSLATE_CLI_TEMP`: テキスト生成時の温度パラメータを設定
- `PLAMO_TRANSLATE_CLI_TOP_P`: top-p（nucleus）サンプリング確率を設定
- `PLAMO_TRANSLATE_CLI_TOP_K`: top-kサンプリング数を設定
- `PLAMO_TRANSLATE_CLI_REPETITION_PENALTY`: 繰り返しペナルティ係数を設定
- `PLAMO_TRANSLATE_CLI_REPETITION_CONTEXT_SIZE`: 繰り返しペナルティのコンテキストサイズを設定

## デプロイ方法

```sh
bash scripts/deploy.sh
```

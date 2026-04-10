# llama-cpp-python (Linux/WSL2) 使用ガイド

本ガイドでは、LinuxおよびWSL2環境においてNVIDIA GPU向けに最適化された`llama-cpp-python`バックエンドを使用した`plamo-translate-cli`の操作方法を説明します。

一般的なセットアップ方法やmacOSでの使用手順については、[README](README.md)を参照してください。

## インストール方法

### 1. グローバルインストール（推奨）
`uv`を使用して`plamo-translate`をグローバルツールとしてインストールできます。GPU機能を有効にするには、インストール時に適切な`CMAKE_ARGS`を指定する必要があります。

```bash
# CUDA 12.8の場合の例
CMAKE_ARGS='-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES="all-major"' \
  uv tool install plamo-translate-cli --with llama-cpp-python --force
```

### 2. ローカル開発環境向けセットアップ
開発作業を行う場合や、特定のプロジェクト内で使用したい場合：
```bash
# CUDAサポート付きでビルド
CMAKE_ARGS='-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES="all-major" -DCUDAToolkit_ROOT=/usr/local/cuda-12.8' \
  uv pip install llama-cpp-python --force-reinstall --no-cache-dir
```
- `-DGGML_CUDA=ON`: CUDA機能を有効にします。
- `-DCMAKE_CUDA_ARCHITECTURES`: GPUアーキテクチャを指定します（例："all-major"、または特定の計算能力レベル"61;89"など）。

## 実行時設定

### 環境変数
これらの変数は翻訳エンジンの動作やパフォーマンスを制御します。

| 変数名 | Default | 説明 |
|---|---|---|
| `PLAMO_TRANSLATE_CLI_MODEL_NAME` | (未設定) | GGUFモデルファイルのパス |
| `PLAMO_TRANSLATE_CHUNK_SIZE` | `512` | 翻訳処理単位あたりの最大文字数。この値を下げる（例：`256`）ことでフィードバック速度が向上します |
| `PLAMO_MAX_TOKENS` | `32768` | コンテキストウィンドウの総サイズ（n_ctx） |
| `PLAMO_TRANSLATE_CLI_TEMP` | `0.0` | 生成時の温度パラメータ（翻訳用途では0.0の設定が推奨されます） |

### CLI引数
基盤となるLlamaインスタンスに対して、生のJSON形式の設定情報を直接渡すことが可能です：
```bash
plamo-translate -m model.gguf --llama-cpp-args '{"n_gpu_layers": -1, "flash_attn": true}'
```

## 使用パターン例

### パイプ処理（標準入出力）
単一ドキュメントの処理や、シェルスクリプトへの組み込みに最適です。
```bash
cat document.md | plamo-translate -m model.gguf > document.ja.md
```
*注: 大容量ファイルは自動的に3行の意味的重複を保持するように分割処理されます*

### 入力テキスト（コマンドライン引数）
コマンドラインに直接入力したテキストを翻訳します。
```bash
plamo-translate --input "Hello, world!" -m model.gguf
```

### バッチ処理
ディレクトリ内のすべての該当ファイルを再帰的に翻訳します。
```bash
# 元のファイルの隣に README.ja.md として出力
plamo-translate バッチ処理 -d ./docs -p "*.md" -m model.gguf

# サブディレクトリに出力する場合（例：docs/ja/README.md）
plamo-translate バッチ処理 -d ./docs -p "*.md" --出力モード ディレクトリ -m model.gguf
```

## 論理処理と安全性

このCLIの`llama-cpp-python`バックエンドには、以下のような安定性向上機能が実装されています：

1.  **動的max_tokens設定**: 出力トークン数の上限は、入力テキストの長さに基づいて自動的に推定されます（`入力文字数 * 2 + 512`）。これにより、モデルが停止トークンを生成できない場合でも、無限に生成を続ける事態を回避できます。
2.  **再帰的チャンク分割処理**: 複雑なMarkdownなどでモデルが想定と異なる行数を生成した場合、エンジンは自動的にそのチャンクを半分に分割し、再帰的に処理を試行します（最大5段階まで）。これにより、行単位での正確な翻訳を保証します。

## トラブルシューティング

### 1. ビルドエラー: "No CMAKE_CUDA_COMPILER could be found"
このエラーは、`nvcc`がPATH環境変数に登録されていないか、CMakeが当該コンパイラを検出できない場合に発生します。

**解決方法**: 以下の設定を`~/.bashrc`に追加してください：
```bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export CUDACXX=/usr/local/cuda-12.8/bin/nvcc
```
設定後、`source ~/.bashrc`を実行し、再度インストールコマンドを実行してください。

### 2. GPUが使用されていない（処理速度が遅い）
翻訳実行時に`nvidia-smi`で状況を確認してください。`plamo-translate`（Pythonプロセス）がプロセスリストに表示されない場合、CPU上で動作していることになります。

**解決方法**: `llama-cpp-python`を正しい`CMAKE_ARGS`設定で再インストールし、ビルドログに`GGML_CUDA: NTT=ON`の出力があることを確認してください。

### 3. 翻訳処理が停止する、または非常に遅い
単一のチャンクの処理に長時間を要し、出力が全く表示されない場合、モデルが無限ループに陥っている可能性があります。

**解決策**:
- チャンクサイズを縮小する: `export PLAMO_TRANSLATE_CHUNK_SIZE=1024`

### 4. 行数不一致警告が頻発する場合
「行数不一致」警告が頻繁に表示される場合:

**解決策**: これは複雑な文書を扱う場合に正常な現象で、システムが精度確保のために行っている処理です。ただし、警告が頻発する場合は、モデルの作業負荷を軽減するため、`PLAMO_TRANSLATE_CHUNK_SIZE`の値を低く設定することをお勧めします。

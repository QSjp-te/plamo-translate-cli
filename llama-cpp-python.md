# llama-cpp-python (Linux/WSL2) Usage Guide

This guide explains how to use the `plamo-translate-cli` with the `llama-cpp-python` backend, optimized for Linux and WSL2 with NVIDIA GPUs.

For general setup and macOS usage, see the [README](README.md).

## Installation

### 1. Global Installation (Recommended)
You can install `plamo-translate` as a global tool using `uv`. To enable GPU support, you need to provide the appropriate `CMAKE_ARGS` during installation.

```bash
# Example for CUDA 12.8
CMAKE_ARGS='-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES="all-major"' \
  uv tool install plamo-translate-cli --with llama-cpp-python --force
```

### 2. Local Development Setup
If you are developing or want to use it within a specific project:
```bash
# Build with CUDA support
CMAKE_ARGS='-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES="all-major" -DCUDAToolkit_ROOT=/usr/local/cuda-12.8' \
  uv pip install llama-cpp-python --force-reinstall --no-cache-dir
```
- `-DGGML_CUDA=ON`: Enables CUDA.
- `-DCMAKE_CUDA_ARCHITECTURES`: Specifies GPU architectures (e.g., "all-major" or specific compute capability like "61;89").

## Runtime Configuration

### Environment Variables
These variables control the translation engine's behavior and performance.

| Variable | Default | Description |
|---|---|---|
| `PLAMO_TRANSLATE_CLI_MODEL_NAME` | (None) | Path to the GGUF model file. |
| `PLAMO_TRANSLATE_CHUNK_SIZE` | `512` | Max characters per translation chunk. Lowering this (e.g., `1024`) provides faster feedback. |
| `PLAMO_MAX_TOKENS` | `32768` | Total context window size (n_ctx). |
| `PLAMO_TRANSLATE_CLI_TEMP` | `0.0` | Generation temperature (0.0 is recommended for translation). |

### CLI Arguments
You can pass raw JSON configuration to the underlying Llama instance:
```bash
plamo-translate -m model.gguf --llama-cpp-args '{"n_gpu_layers": -1, "flash_attn": true}'
```

## Usage Patterns

### Pipe (Standard Input/Output)
Ideal for processing single documents or integrating into shell scripts.
```bash
cat document.md | plamo-translate -m model.gguf > document.ja.md
```
*Note: Large files are automatically chunked with a 3-line semantic overlap to maintain consistency.*

### Input Text (CLI Argument)
Translate text provided directly in the command line.
```bash
plamo-translate --input "Hello, world!" -m model.gguf
```

### Batch Processing
Recursively translate all matching files in a directory.
```bash
# Output as README.ja.md next to original
plamo-translate batch -d ./docs -p "*.md" -m model.gguf

# Output to a subdirectory (e.g., docs/ja/README.md)
plamo-translate batch -d ./docs -p "*.md" --output-mode directory -m model.gguf
```

## Logic & Safety

The `llama-cpp-python` backend in this CLI includes several stability features:

1.  **Dynamic max_tokens**: The output token limit is automatically estimated based on input length (`input_chars * 2 + 512`). This prevents the model from entering an infinite generation loop if it fails to produce a stop token.
2.  **Recursive Chunk Splitting**: If the model produces a different number of lines than expected (common in complex Markdown), the engine automatically splits that chunk in half and retries recursively (up to 5 levels) to ensure line-for-line accuracy.

## Troubleshooting

### 1. Build Error: "No CMAKE_CUDA_COMPILER could be found"
This happens when `nvcc` is not in your PATH or CMake cannot locate it.

**Solution**: Ensure these are in your `~/.bashrc`:
```bash
export PATH=/usr/local/cuda-12.8/bin:$PATH
export CUDACXX=/usr/local/cuda-12.8/bin/nvcc
```
Then run `source ~/.bashrc` and try the install command again.

### 2. GPU is not being used (Slow performance)
Check `nvidia-smi` while translating. If `plamo-translate` (Python) doesn't appear in the process list, it's running on CPU.

**Solution**: Re-install `llama-cpp-python` with the correct `CMAKE_ARGS` and ensure the build logs show `GGML_CUDA: NTT=ON`.

### 3. Translation hangs or is extremely slow
If a single chunk takes a long time without any output, the model might be in an infinite loop.

**Solution**: 
- Reduce chunk size: `export PLAMO_TRANSLATE_CHUNK_SIZE=1024`

### 4. Line count mismatch warnings
If you see frequent "Line count mismatch" warnings:

**Solution**: This is normal for complex documents as the system tries to ensure accuracy. However, if it happens too often, try lowering `PLAMO_TRANSLATE_CHUNK_SIZE` to make the model's task easier.

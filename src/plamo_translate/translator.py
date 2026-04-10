import json
import logging
import os
import sys
from typing import List, Tuple

logger = logging.getLogger(__name__)

# Constants
MAX_CHARS_PER_CHUNK = int(os.getenv("PLAMO_TRANSLATE_CHUNK_SIZE", "512")) 
OVERLAP_LINES = 3
MAX_LINE_LENGTH_WARN = 4096
MAX_RECURSION_DEPTH = 5
DEFAULT_N_CTX = 32768
DEFAULT_N_GPU_LAYERS = -1
DEFAULT_TEMPERATURE = 0.0
DEFAULT_TOP_P = 0.98
DEFAULT_TOP_K = 0
STOP_TOKENS = ["<|plamo:op|>"]

class TranslationError(Exception):
    """Custom exception for translation errors."""
    pass

def build_prompt(input_text: str, from_lang: str, to_lang: str) -> str:
    """翻訳プロンプトを構築する。"""
    prompt = "<|plamo:op|>dataset\ntranslation\n"

    if from_lang:
        prompt += f"<|plamo:op|>input lang={from_lang}\n"
    else:
        prompt += "<|plamo:op|>input\n"

    prompt += input_text
    if not input_text.endswith("\n"):
        prompt += "\n"

    if to_lang:
        prompt += f"<|plamo:op|>output lang={to_lang}\n"
    else:
        prompt += "<|plamo:op|>output\n"

    return prompt

def check_long_lines(lines: list[str]) -> list[tuple[int, int]]:
    """MAX_LINE_LENGTH_WARN を超える行を検出する。"""
    result = []
    for i, line in enumerate(lines, 1):
        if len(line) > MAX_LINE_LENGTH_WARN:
            result.append((i, len(line)))
    return result

def split_lines_into_chunks(lines: list[str], max_chars: int = MAX_CHARS_PER_CHUNK) -> list[list[str]]:
    """行を文字数上限でチャンクに分割する。"""
    chunks: list[list[str]] = []
    current_chunk: list[str] = []
    current_size = 0

    for line in lines:
        line_size = len(line) + 1  # +1 は改行文字分

        if line_size > max_chars:
            if current_chunk:
                chunks.append(current_chunk)
                current_chunk = []
                current_size = 0
            chunks.append([line])
            continue

        if current_size + line_size > max_chars and current_chunk:
            chunks.append(current_chunk)
            current_chunk = []
            current_size = 0

        current_chunk.append(line)
        current_size += line_size

    if current_chunk:
        chunks.append(current_chunk)

    return chunks

def _estimate_max_tokens(input_text: str) -> int:
    """入力テキストに基づいて max_tokens の上限を推定する。

    翻訳は入力とほぼ同じ長さの出力を生成するため、
    入力文字数の 4 倍（≒トークン数換算で十分な余裕）を上限とする。
    最低値は 1024 トークン、上限は n_ctx 
    """
    n_ctx = int(os.getenv("PLAMO_MAX_TOKENS", str(DEFAULT_N_CTX)))
    # 文字数の 2 倍 +  512 トークン程度に制限
    estimated = max(512, int(len(input_text) * 2) + 512)
    return min(estimated, n_ctx)


def call_model(model, prompt: str, input_text: str = "") -> str:
    """llama-cpp-python でテキスト生成を実行する。"""
    max_tokens = _estimate_max_tokens(input_text if input_text else prompt)
    sys.stderr.write(f"  [debug] max_tokens={max_tokens} (input_chars={len(input_text or prompt)})\n")

    response = model.create_completion(
        prompt=prompt,
        max_tokens=max_tokens,
        temperature=float(os.getenv("PLAMO_TRANSLATE_CLI_TEMP", str(DEFAULT_TEMPERATURE))),
        top_p=float(os.getenv("PLAMO_TRANSLATE_CLI_TOP_P", str(DEFAULT_TOP_P))),
        top_k=int(os.getenv("PLAMO_TRANSLATE_CLI_TOP_K", str(DEFAULT_TOP_K))),
        stop=STOP_TOKENS,
        stream=False,
    )
    return response["choices"][0]["text"]

def translate_chunk(
    model,
    input_lines: list[str],
    overlap_count: int,
    from_lang: str,
    to_lang: str,
    depth: int = 0,
) -> list[str]:
    """1チャンクを翻訳し、オーバーラップを除去した結果を返す。行数不一致の場合は分割リトライ。"""
    if not input_lines:
        return []

    if depth > MAX_RECURSION_DEPTH:
        sys.stderr.write(f"Warning: Max recursion depth ({MAX_RECURSION_DEPTH}) reached. Skipping split.\n")
        return input_lines[overlap_count:]

    input_text = "\n".join(input_lines)
    expected_line_count = len(input_lines)

    prompt = build_prompt(input_text, from_lang, to_lang)
    output_text = call_model(model, prompt, input_text=input_text)
    output_lines = output_text.split("\n")

    # 末尾の空文字を除去（split の仕様で末尾改行があると空文字が入る）
    if output_lines and output_lines[-1] == "":
        output_lines = output_lines[:-1]

    if len(output_lines) == expected_line_count:
        return output_lines[overlap_count:]

    # 行数不一致: チャンクを半分に分割してリトライ
    if len(input_lines) <= 1:
        sys.stderr.write(
            f"Warning: Single line translation returned {len(output_lines)} lines "
            f"instead of 1. Using raw output.\n"
        )
        return ["\n".join(output_lines)]

    sys.stderr.write(
        f"Warning: Line count mismatch (expected {expected_line_count}, "
        f"got {len(output_lines)}). Splitting chunk and retrying.\n"
    )
    mid = len(input_lines) // 2
    # overlap は最初の成分にのみ適用
    first_half = translate_chunk(model, input_lines[:mid], overlap_count, from_lang, to_lang, depth + 1)
    second_half = translate_chunk(model, input_lines[mid:], 0, from_lang, to_lang, depth + 1)
    return first_half + second_half

def translate_text(
    model,
    text: str,
    from_lang: str,
    to_lang: str,
    max_chars_per_chunk: int = MAX_CHARS_PER_CHUNK,
) -> str:
    """テキスト全体を翻訳する"""
    # handle empty input
    if not text.strip():
        return text

    # normalize newlines to avoid confusion
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # 末尾の改行による空文字列を除去（head, cat 等は末尾に \n を付与する）
    trailing_newline = text.endswith("\n")
    if trailing_newline:
        text = text.rstrip("\n")

    lines = text.split("\n")
    total_input_lines = len(lines)

    # 長い行の警告
    long_lines = check_long_lines(lines)
    for line_num, char_count in long_lines:
        sys.stderr.write(
            f"Warning: Line {line_num} has {char_count} characters "
            f"(threshold: {MAX_LINE_LENGTH_WARN})\n"
        )

    chunks = split_lines_into_chunks(lines, max_chars_per_chunk)

    if len(chunks) == 1:
        result_lines = translate_chunk(model, chunks[0], 0, from_lang, to_lang)
        result = "\n".join(result_lines)
        if trailing_newline:
            result += "\n"
        return result

    translated_lines: list[str] = []
    prev_chunk_lines: list[str] = []

    for i, chunk_lines in enumerate(chunks):
        if i > 0 and len(prev_chunk_lines) >= OVERLAP_LINES:
            overlap = prev_chunk_lines[-OVERLAP_LINES:]
            input_lines = overlap + chunk_lines
            overlap_count = OVERLAP_LINES
        elif i > 0 and len(prev_chunk_lines) > 0:
            overlap = prev_chunk_lines
            input_lines = overlap + chunk_lines
            overlap_count = len(overlap)
        else:
            input_lines = chunk_lines
            overlap_count = 0

        sys.stderr.write(
            f"Translating chunk {i+1}/{len(chunks)} "
            f"({len(chunk_lines)} lines, overlap: {overlap_count})...\n"
        )

        result = translate_chunk(model, input_lines, overlap_count, from_lang, to_lang)
        translated_lines.extend(result)
        prev_chunk_lines = chunk_lines

    if len(translated_lines) != total_input_lines:
        sys.stderr.write(
            f"Warning: Final line count mismatch: input={total_input_lines}, "
            f"output={len(translated_lines)}. The format might be slightly altered.\n"
        )

    result = "\n".join(translated_lines)
    if trailing_newline:
        result += "\n"
    return result

class DirectTranslator:
    """MCPサーバーを経由しない直接翻訳エンジン"""

    def __init__(self, model_path: str, llama_cpp_args: dict | None = None):
        from llama_cpp import Llama

        model_path = os.path.expanduser(model_path)

        defaults = {
            "n_gpu_layers": DEFAULT_N_GPU_LAYERS,
            "n_ctx": int(os.getenv("PLAMO_MAX_TOKENS", str(DEFAULT_N_CTX))),
            "flash_attn": True,
            "verbose": False,
        }
        if llama_cpp_args:
            if "model_path" in llama_cpp_args:
                raise ValueError(
                    "Error: 'model_path' in --llama-cpp-args conflicts with -m/--model. "
                    "Use -m only."
                )
            defaults.update(llama_cpp_args)

        self.model = Llama(model_path=model_path, **defaults)

    def translate(self, text: str, from_lang: str = "", to_lang: str = "Japanese") -> str:
        """テキストを翻訳する"""
        return translate_text(self.model, text, from_lang, to_lang)

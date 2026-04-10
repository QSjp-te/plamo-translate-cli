import sys
from pathlib import Path
from typing import List

def find_target_files(
    directory: str,
    patterns: List[str],
    recursive: bool,
) -> List[Path]:
    """翻訳対象ファイルを探索する"""
    root = Path(directory)
    if not root.exists():
        raise FileNotFoundError(f"Directory not found: {directory}")

    files: set[Path] = set()
    for pattern in patterns:
        if recursive:
            files.update(root.rglob(pattern))
        else:
            files.update(root.glob(pattern))
    
    return sorted(list(files))

def get_output_path(
    input_path: Path,
    output_mode: str,
    suffix: str,
    output_dir: str,
) -> Path:
    """出力ファイルパスを生成する"""
    if output_mode == "suffix":
        stem = input_path.stem
        ext = input_path.suffix
        return input_path.parent / f"{stem}{suffix}{ext}"
    elif output_mode == "directory":
        out_root = input_path.parent / output_dir
        out_root.mkdir(parents=True, exist_ok=True)
        return out_root / input_path.name
    else:
        raise ValueError(f"Unknown output_mode: {output_mode}")

def batch_translate(
    directory: str,
    patterns: List[str],
    translator,  # DirectTranslator
    from_lang: str,
    to_lang: str,
    output_mode: str = "suffix",
    suffix: str = ".ja",
    output_dir: str = "ja",
    recursive: bool = False,
) -> None:
    """ディレクトリ内のファイルを一括翻訳する"""
    try:
        files = find_target_files(directory, patterns, recursive)
    except FileNotFoundError as e:
        sys.stderr.write(f"Error: {e}\n")
        sys.exit(1)
        
    sys.stderr.write(f"Found {len(files)} files to translate.\n")

    success_count = 0
    error_count = 0

    for i, file_path in enumerate(files, 1):
        sys.stderr.write(f"[{i}/{len(files)}] Translating {file_path}...\n")
        try:
            # Skip output files if they already exist in suffix mode to avoid infinite loops
            # or skip if it's already a translated file based on suffix
            if output_mode == "suffix" and file_path.name.endswith(f"{suffix}{file_path.suffix}"):
                sys.stderr.write(f"  → Skipping already translated file: {file_path}\n")
                continue

            input_text = file_path.read_text(encoding="utf-8")
            result = translator.translate(input_text, from_lang, to_lang)
            output_path = get_output_path(file_path, output_mode, suffix, output_dir)
            
            output_path.write_text(result, encoding="utf-8")
            sys.stderr.write(f"  → Saved to {output_path}\n")
            success_count += 1
        except Exception as e:
            sys.stderr.write(f"  → Error: {e}\n")
            error_count += 1

    sys.stderr.write(f"\nBatch processing complete.\nSuccess: {success_count}, Errors: {error_count}\n")

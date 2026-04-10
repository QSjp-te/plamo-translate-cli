#!/usr/bin/env python3
import argparse
import asyncio
import atexit
import json
import logging
import multiprocessing
import os
import readline
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List

from plamo_translate import __version__
from plamo_translate.clients import translate
from plamo_translate.servers.utils import (
    PLAMO_TRANSLATE_CLI_REPETITION_CONTEXT_SIZE,
    PLAMO_TRANSLATE_CLI_REPETITION_PENALTY,
    SUPPORTED_LANGUAGES,
    update_config,
    verify_mcp_server_ready,
)

os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"

logger = logging.getLogger(__name__)


def start_mcp_server(backend_type: str, log_level: str, show_progress: bool = False) -> None:
    # To avoid showing warnings related to resource_tracker
    signal.signal(signal.SIGTERM, lambda _signal_number, _frame: exit(0))
    if backend_type == "mlx":
        from plamo_translate.servers.mlx import server as mlx_server

        server = mlx_server.PLaMoTranslateServer(log_level=log_level, show_progress=show_progress)
        try:
            server.run(transport="streamable-http")
        except Exception as e:
            print(f"Error during server running: {e}")
    elif backend_type == "llama-cpp":
        from plamo_translate.servers.llama_cpp import server as llama_cpp_server

        server = llama_cpp_server.PLaMoTranslateServer(log_level=log_level, show_progress=show_progress)
        try:
            server.run(transport="streamable-http")
        except Exception as e:
            print(f"Error during server running: {e}")
    elif backend_type == "vllm":
        from plamo_translate.servers.vllm import server as vllm_server

        server = vllm_server.PLaMoTranslateServer(log_level=log_level, show_progress=show_progress)
        try:
            server.run(transport="streamable-http")
        except Exception as e:
            print(f"Error during server running: {e}")
    else:
        raise ValueError(f"Unsupported backend type: {backend_type}")


def check_server_running() -> bool:
    config = update_config()
    if "port" not in config:
        return False
    port = config["port"]
    tools = asyncio.run(verify_mcp_server_ready(port))
    if "plamo-translate" in tools:
        return True
    return False


def wait_for_server_ready() -> None:
    while not check_server_running():
        time.sleep(0.1)


async def print_translation(
    client: translate.MCPClient, messages: List[Dict[str, str]], stream: bool
) -> List[Dict[str, str]]:
    async for result in client.translate(messages):
        if not stream:
            print(result, end="", flush=True)
        else:
            messages[-1]["content"] += result
            print(result, end="", flush=True)

    return messages


def run_translate(args: argparse.Namespace) -> None:
    from plamo_translate.translator import DirectTranslator
    import json

    llama_cpp_args = None
    if args.llama_cpp_args:
        try:
            llama_cpp_args = json.loads(args.llama_cpp_args)
        except json.JSONDecodeError as e:
            print(f"Error parsing --llama-cpp-args: {e}")
            sys.exit(1)

    # Use DirectTranslator (No MCP server needed for direct CLI usage)
    try:
        translator = DirectTranslator(
            model_path=args.model,
            llama_cpp_args=llama_cpp_args,
        )
    except Exception as e:
        print(f"Error initializing translator: {e}")
        sys.exit(1)

    from_lang = args.from_lang
    if from_lang == "English|Japanese":
        from_lang = ""  # Let the model detect

    to_lang = args.to

    if args.interactive:
        history_file = Path.home() / ".plamo_translate_history"
        if not history_file.exists():
            history_file.touch()
        try:
            readline.read_history_file(history_file)
            readline.set_history_length(-1)
        except Exception:
            print(f"History file {history_file} not found. Starting a new history file.")
        atexit.register(readline.write_history_file, history_file)
        print("Interactive mode enabled (Direct Mode). Type your input below (Ctrl+D to exit).")

        while True:
            try:
                input_text = input("> ")
                if input_text.strip() == "":
                    continue

                result = translator.translate(input_text, from_lang, to_lang)
                print(result)

            except KeyboardInterrupt:
                print("\nTranslation interrupted by user (Ctrl+C).")
                sys.exit(0)
            except EOFError:
                print("\nCtrl+D received. Exiting.")
                sys.exit(0)
            except Exception as e:
                print(f"\nError: {e}")

    else:
        # Non-interactive mode
        if args.input is None:
            input_text = sys.stdin.read()
        else:
            input_text = args.input

        try:
            result = translator.translate(input_text, from_lang, to_lang)
            print(result)
        except Exception as e:
            print(f"Error during translation: {e}")
            sys.stderr.write(f"Error: {e}\n")
            sys.exit(1)

    sys.exit(0)


def main() -> None:
    global_parser = argparse.ArgumentParser(add_help=False)
    global_parser.add_argument(
        "--version",
        "-v",
        action="version",
        version="%(prog)s {version}".format(version=__version__),
        help="Show program's version number and exit.",
    )

    # Add arguments for the default command (translate)
    # These will be used if no subcommand is provided
    global_parser.add_argument("--input", type=str, help="Input text to translate", default=None)
    global_parser.add_argument(
        "--from",
        type=str,
        help="Input language for translation",
        default="English|Japanese",
        choices=SUPPORTED_LANGUAGES,
        dest="from_lang",
    )
    global_parser.add_argument(
        "--to",
        type=str,
        help="Output language for translation",
        default="",
        choices=SUPPORTED_LANGUAGES + [""],
    )
    global_parser.add_argument(
        "--model",
        "-m",
        type=str,
        default=os.getenv("PLAMO_TRANSLATE_CLI_MODEL_NAME", ""),
        help="Path to the GGUF model file (for llama-cpp) or model name (for mlx)",
    )
    global_parser.add_argument(
        "--backend-type",
        type=str,
        default="mlx" if sys.platform == "darwin" else "llama-cpp",
        choices=["mlx", "llama-cpp", "vllm"],
        help="Server backend to use (default: mlx on macOS, llama-cpp elsewhere)",
    )
    global_parser.add_argument(
        "--llama-cpp-args",
        type=str,
        default=None,
        help='JSON string of extra args for Llama() constructor. '
             'Example: \'{"n_gpu_layers": 20, "n_ctx": 16384}\'',
    )
    global_parser.add_argument(
        "--precision",
        "-p",
        type=str,
        default="4bit",
        choices=["4bit", "8bit", "bf16"],
        help="Model parameter's precision to use (default: 4bit)",
    )
    global_parser.add_argument(
        "--no-stream",
        action="store_true",
        help="Enable batch processing mode for translation",
    )
    global_parser.add_argument(
        "--interactive",
        "-i",
        action="store_true",
        help="Enable interactive mode for translation",
    )

    # Create the parser for the subcommands
    parser = argparse.ArgumentParser(description="PLaMo Translate CLI", parents=[global_parser])

    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    _ = subparsers.add_parser("server", help="Run the server", parents=[global_parser])
    _ = subparsers.add_parser(
        "show-claude-config", help="Show the MCP server config for Claude Desktop", parents=[global_parser]
    )

    batch_parser = subparsers.add_parser("batch", help="Batch translate files", parents=[global_parser])
    batch_parser.add_argument("-d", "--dir", type=str, required=True, help="Target directory")
    batch_parser.add_argument(
        "-pt", "--pattern", type=str, action="append", default=None,
        help="File patterns to match (can be specified multiple times, default: ['*.md'])"
    )
    batch_parser.add_argument(
        "--output-mode", type=str, default="suffix", choices=["suffix", "directory"],
        help="Output mode: 'suffix' (README.ja.md) or 'directory' (ja/README.md)"
    )
    batch_parser.add_argument("--suffix", type=str, default=".ja", help="Output suffix (default: .ja)")
    batch_parser.add_argument("--output-dir", type=str, default="ja", help="Output directory name (default: ja)")
    batch_parser.add_argument("-R", "--recursive", action="store_true", default=False, help="Recursive search (default: False)")

    args = parser.parse_args()

    # Route to appropriate command handler
    if hasattr(args, "version") and args.version:
        # The version action should have already exited, but as a fallback:
        sys.exit(0)

    if PLAMO_TRANSLATE_CLI_REPETITION_PENALTY is not None and PLAMO_TRANSLATE_CLI_REPETITION_CONTEXT_SIZE is None:
        raise ValueError(
            "If PLAMO_TRANSLATE_CLI_REPETITION_PENALTY is set, "
            "PLAMO_TRANSLATE_CLI_REPETITION_CONTEXT_SIZE must also be set."
        )
    elif PLAMO_TRANSLATE_CLI_REPETITION_PENALTY is None and PLAMO_TRANSLATE_CLI_REPETITION_CONTEXT_SIZE is not None:
        raise ValueError(
            "If PLAMO_TRANSLATE_CLI_REPETITION_CONTEXT_SIZE is set, "
            "PLAMO_TRANSLATE_CLI_REPETITION_PENALTY must also be set."
        )

    if sys.stdin.isatty() and args.input is None:
        args.interactive = True
        logging.basicConfig(level=logging.ERROR)
        os.environ["PLAMO_TRANSLATE_CLI_SERVER_LOG_LEVEL"] = "CRITICAL"
    else:
        args.interactive = False
        logging.basicConfig(level=logging.CRITICAL)
        os.environ["PLAMO_TRANSLATE_CLI_SERVER_LOG_LEVEL"] = "CRITICAL"

    args.stream = not args.no_stream
    if args.backend_type == "mlx":
        if args.model != "":
            model_name = args.model
        elif args.precision == "4bit":
            model_name = "mlx-community/plamo-2-translate"
        elif args.precision == "8bit":
            model_name = "mlx-community/plamo-2-translate-8bit"
        elif args.precision == "bf16":
            model_name = "mlx-community/plamo-2-translate-bf16"
    elif args.backend_type == "llama-cpp":
        # For llama-cpp, model_name is typically a path to a GGUF file
        model_name = args.model
        if model_name == "":
            print(
                "Error: For llama-cpp backend, please specify the GGUF model path via --model (-m) or PLAMO_TRANSLATE_CLI_MODEL_NAME environment variable."
            )
            sys.exit(1)

    update_config(backend_type=args.backend_type, model_name=model_name)

    if "PLAMO_TRANSLATE_CLI_MODEL_NAME" not in os.environ:
        os.environ["PLAMO_TRANSLATE_CLI_MODEL_NAME"] = model_name

    if args.command == "server":
        logging.basicConfig(level=logging.INFO)
        if check_server_running():
            print("MCP server is already running. Skipping server start.")
            sys.exit(0)
        while not check_server_running():
            try:
                logger.info("Starting server...")
                start_mcp_server(args.backend_type, "INFO", True)
                logger.info("The server is running (Ctrl+C to stop)")
            except KeyboardInterrupt:
                logger.error("\nCtrl+C received. Exiting.")
                break
            except EOFError:
                logger.error("\nCtrl+D received. Exiting.")
                break
            except Exception as e:
                logger.error(f"An error occurred: {str(e)}: {e}. Restarting server...")

    elif args.command == "show-claude-config":
        cmd = subprocess.run(["which", "npx"], check=True, capture_output=True, text=True)
        if cmd.returncode != 0:
            logger.error("npx command not found. Please install Node.js and npx.")
            exit(1)
        npx_path = cmd.stdout.strip()
        config = update_config()
        print(
            json.dumps(
                {
                    "mcpServers": {
                        "plamo-translate": {
                            "command": npx_path,
                            "args": [
                                "-y",
                                "mcp-remote",
                                f"http://localhost:{config['port']}/mcp",
                                "--allow-http",
                                "--transport",
                                "http-only",
                            ],
                            "env": {"PATH": os.environ["PATH"]},
                        }
                    }
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    elif args.command == "batch":
        from plamo_translate.translator import DirectTranslator
        from plamo_translate.batch import batch_translate
        
        patterns = args.pattern if args.pattern else ["*.md"]
        
        llama_cpp_args = None
        if args.llama_cpp_args:
            llama_cpp_args = json.loads(args.llama_cpp_args)
            
        translator = DirectTranslator(
            model_path=args.model,
            llama_cpp_args=llama_cpp_args,
        )
        
        from_lang = args.from_lang
        if from_lang == "English|Japanese":
            from_lang = ""
            
        batch_translate(
            directory=args.dir,
            patterns=patterns,
            translator=translator,
            from_lang=from_lang,
            to_lang=args.to,
            output_mode=args.output_mode,
            suffix=args.suffix,
            output_dir=args.output_dir,
            recursive=args.recursive,
        )
    else:
        run_translate(args)


if __name__ == "__main__":
    main()

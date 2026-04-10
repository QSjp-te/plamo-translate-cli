import asyncio
import contextlib
import importlib.resources
import logging
import os
from typing import Tuple

from llama_cpp import Llama
from mcp.server.fastmcp import Context, FastMCP

from plamo_translate.servers.utils import (
    INSTRUCTION,
    PLAMO_MAX_TOKENS,
    PLAMO_TRANSLATE_CLI_MODEL_NAME,
    PLAMO_TRANSLATE_CLI_TEMP,
    PLAMO_TRANSLATE_CLI_TOP_K,
    PLAMO_TRANSLATE_CLI_TOP_P,
    TranslateRequest,
    construct_llm_input,
    find_free_port,
    update_config,
)

logger = logging.getLogger(__name__)


class PLaMoTranslateServer(FastMCP):
    """PLaMo Translate Server using FastMCP and llama-cpp-python."""

    def __init__(self, log_level: str, show_progress: bool = False) -> None:
        super().__init__(
            name="plamo-translate",
            instructions=INSTRUCTION,
            log_level=log_level,
            stateless_http=False,
            host="127.0.0.1",
            port=find_free_port(),
            lifespan=self.lifespan,
        )

        self.show_progress = show_progress
        self.model = self.load_model()

        self.add_tool(
            fn=self.translate,
            name="plamo-translate",
            description=INSTRUCTION,
        )

    @contextlib.asynccontextmanager
    async def lifespan(self, server: FastMCP):
        try:
            yield
        finally:
            pass

    def load_model(self) -> Llama:
        """Load the llama-cpp model."""
        model_path = os.path.expanduser(os.getenv("PLAMO_TRANSLATE_CLI_MODEL_NAME", PLAMO_TRANSLATE_CLI_MODEL_NAME))
        # Check if the path exists
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Model file not found at {model_path}")

        update_config(model_name=model_path)

        # Initialize Llama-cpp
        # n_gpu_layers=-1 to use all GPU layers if possible
        # n_ctx should be enough for the translation task
        llm = Llama(
            model_path=model_path,
            n_gpu_layers=-1,
            n_ctx=int(PLAMO_MAX_TOKENS),
            verbose=self.show_progress,
            flash_attn=True,
        )
        return llm

    async def translate(self, request: TranslateRequest, stream: bool, context: Context) -> str:
        """Run the translation tool"""
        logger.info(f"Received translation request: {context.request_id}")
        try:
            messages = construct_llm_input(request)
            
            # Construct the prompt manually for llama-cpp as we don't have a tokenizer object like in MLX
            # But plamo-2-translate uses a very specific prompt format as shown in the vLLM sample.
            # <|plamo:op|>dataset\ntranslation\n<|plamo:op|>input lang=English\n...\n<|plamo:op|>output lang=Japanese\n
            
            # The construct_llm_input already handles the message formatting to some extent.
            # We need to wrap it with the dataset/translation header.
            
            prompt = "<|plamo:op|>dataset\ntranslation\n"
            for i, msg in enumerate(messages):
                prompt += f"<|plamo:op|>{msg.content}"
                if i < len(messages) - 1:
                    prompt += "\n"
            
            # llama-cpp-python generation
            translation = ""
            segments_count = 0

            # Running in a separate thread to not block asyncio loop
            def generate():
                return self.model.create_completion(
                    prompt=prompt,
                    max_tokens=int(PLAMO_MAX_TOKENS),
                    temperature=float(PLAMO_TRANSLATE_CLI_TEMP),
                    top_p=float(PLAMO_TRANSLATE_CLI_TOP_P),
                    top_k=int(PLAMO_TRANSLATE_CLI_TOP_K),
                    stream=True,
                    stop=["<|plamo:op|>"],
                )

            for response in await asyncio.to_thread(generate):
                chunk = response["choices"][0]["text"]
                if chunk:
                    translation += chunk
                    segments_count += 1
                    if stream:
                        await context.report_progress(
                            progress=segments_count,
                            total=None,
                            message=chunk,
                        )
                        await asyncio.sleep(0)

            if not stream:
                return translation
            else:
                return ""

        except Exception as e:
            logger.error(f"Translation error: {str(e)}")
            raise e

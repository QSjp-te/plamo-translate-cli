"""vLLM バックエンドサーバー（未実装）。

HuggingFace 公式の Usage:
    import vllm
    llm = vllm.LLM(
        model="pfnet/plamo-2-translate",
        trust_remote_code=True,
        max_model_len=2000,
        max_num_batched_tokens=2000,
    )
    responses = llm.generate(
        [prompt],
        sampling_params=vllm.SamplingParams(
            temperature=0,
            max_tokens=1024,
            stop=["<|plamo:op|>"],
        ),
    )
"""

# import vllm  # コメントアウト: 実行時にダウンロードさせない

class PLaMoTranslateServer:
    """vLLM バックエンドの PLaMo 翻訳サーバー。

    現在は未実装。テスト環境が整い次第実装する。
    """
    def __init__(self, *args, **kwargs):
        raise NotImplementedError(
            "vLLM backend is not yet implemented. "
            "Please use --backend-type llama-cpp instead."
        )

    def run(self, *args, **kwargs):
        pass

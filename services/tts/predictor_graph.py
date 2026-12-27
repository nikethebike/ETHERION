"""Capture the fixed-size Qwen3-TTS code predictor for one serial worker."""

import logging
from types import SimpleNamespace

import torch

logger = logging.getLogger(__name__)


def predict_codes(predictor, inputs, steps, temperature, top_k, sample):
    """Unroll a single unpadded frame, keeping the model's own KV cache."""
    cache = None
    token = None
    codes = []
    for step in range(steps):
        result = predictor(
            inputs_embeds=inputs if step == 0 else None,
            input_ids=token,
            generation_steps=step,
            past_key_values=cache,
            use_cache=True,
            # SDPA handles the causal two-token prefix. Subsequent queries
            # attend to the whole prefix, with no padding or future tokens.
            attention_mask={"full_attention": None},
        )
        cache = result.past_key_values
        scores = result.logits[:, -1, :].float() / temperature
        if sample:
            threshold = scores.topk(top_k).values[:, -1:]
            scores = scores.masked_fill(scores < threshold, -torch.inf)
            token = torch.multinomial(scores.softmax(dim=-1), num_samples=1)
        else:
            token = scores.argmax(dim=-1, keepdim=True)
        codes.append(token)
    return torch.cat(codes, dim=-1)


class PredictorGraph:
    """Instance-local acceleration for the pinned Qwen3-TTS sampling settings."""

    def __init__(self, predictor):
        self.predictor = predictor
        self.original = predictor.generate
        self.graph = None
        self.disabled = False

    def _supported(self, x, options):
        return (
            x.is_cuda and x.ndim == 3 and x.shape[:2] == (1, 2)
            and self.predictor.config._attn_implementation == "sdpa"
            and not self.predictor.model.has_sliding_layers
            and isinstance(options.get("do_sample"), bool)
            and options == {
                "max_new_tokens": 15, "do_sample": options["do_sample"], "top_p": 1.0,
                "top_k": 50, "temperature": 0.9,
                "output_hidden_states": True, "return_dict_in_generate": True,
            }
        )

    def _capture(self, x, options):
        # Warm-up and parity checks must not advance the caller's RNG.
        with torch.cuda.device(x.device), torch.random.fork_rng(devices=[x.device]):
            state = torch.cuda.get_rng_state(x.device)
            expected = self.original(inputs_embeds=x, **options).sequences
            self.inputs = x.clone().contiguous()
            stream = torch.cuda.Stream(device=x.device)
            stream.wait_stream(torch.cuda.current_stream())
            args = (self.predictor, self.inputs, options["max_new_tokens"],
                    options["temperature"], options["top_k"], options["do_sample"])
            with torch.cuda.stream(stream):
                for _ in range(3):
                    predict_codes(*args)
            stream.synchronize()
            graph = torch.cuda.CUDAGraph()
            with torch.cuda.graph(graph, stream=stream):
                self.codes = predict_codes(*args)
            torch.cuda.set_rng_state(state, x.device)
            graph.replay()
            if not torch.equal(self.codes, expected):
                raise RuntimeError("Captured codes differ from Qwen's reference output")
            self.options = options
            self.graph = graph

    def __call__(self, *args, **kwargs):
        options = dict(kwargs)
        x = options.pop("inputs_embeds", None)
        if self.disabled or args or x is None or not self._supported(x, options):
            return self.original(*args, **kwargs)
        if self.graph is None:
            try:
                self._capture(x, options)
            except RuntimeError as error:
                self.disabled = True
                logger.warning("Using standard Qwen predictor: %s", error)
                return self.original(*args, **kwargs)
        if self.options != options:
            return self.original(*args, **kwargs)
        if (x.shape, x.dtype, x.device) != (self.inputs.shape, self.inputs.dtype, self.inputs.device):
            return self.original(*args, **kwargs)
        self.inputs.copy_(x)
        self.graph.replay()
        # The next replay overwrites the graph's output buffer.
        return SimpleNamespace(sequences=self.codes.clone())

    def close(self):
        self.predictor.generate = self.original
        self.graph = None

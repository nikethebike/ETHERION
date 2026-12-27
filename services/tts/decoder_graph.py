"""Fixed-capacity, single-stream decode graph for Qwen3-TTS."""

import logging

import torch
from transformers.cache_utils import DynamicCache, StaticCache
from transformers.modeling_outputs import BaseModelOutputWithPast


class DecoderGraph:
    """Keep normal prefill and cache ownership, replay only one-token SDPA steps."""

    capacity = 512

    def __init__(self, decoder):
        self.decoder = decoder
        self.original = decoder.forward
        self.graph = None
        self.disabled = False
        self.active = None

    def _copy_prefix(self, cache):
        for index, layer in enumerate(cache.layers):
            self.static.update(layer.keys, layer.values, index)
        self.active = cache

    def _update_inputs(self, kwargs):
        self.inputs.copy_(kwargs["inputs_embeds"])
        self.position.copy_(kwargs["position_ids"])
        self.offset.copy_(kwargs["cache_position"])
        mask = kwargs["attention_mask"]
        self.mask.zero_()
        self.mask[0, 0, :, :mask.size(1)].copy_(mask)

    def _run(self):
        output = self.original(
            inputs_embeds=self.inputs, attention_mask=self.mask, position_ids=self.position,
            cache_position=self.offset, past_key_values=self.static, use_cache=True,
            output_hidden_states=True, output_attentions=False,
        )
        return torch.stack(output.hidden_states)

    def _capture(self, kwargs):
        x = kwargs["inputs_embeds"]
        self.static = StaticCache(config=self.decoder.config, max_cache_len=self.capacity)
        self._copy_prefix(kwargs["past_key_values"])
        self.inputs = torch.empty_like(x)
        self.position = torch.empty_like(kwargs["position_ids"])
        self.offset = torch.empty_like(kwargs["cache_position"])
        self.mask = torch.empty((1, 1, 1, self.capacity), dtype=torch.bool, device=x.device)
        self._update_inputs(kwargs)
        stream = torch.cuda.Stream(device=x.device)
        stream.wait_stream(torch.cuda.current_stream())
        with torch.cuda.stream(stream):
            for _ in range(3):
                self._run()
        stream.synchronize()
        graph = torch.cuda.CUDAGraph()
        with torch.cuda.graph(graph, stream=stream):
            self.states = self._run()
        # Padding the SDPA mask can change FP16 rounding. Compare the first
        # hidden vector against the unpadded path before serving any codes.
        layers = kwargs["past_key_values"].layers
        reference_cache = DynamicCache([(layer.keys, layer.values) for layer in layers])
        reference = self.original(**{**kwargs, "past_key_values": reference_cache})
        graph.replay()
        expected = reference.last_hidden_state.float()
        delta = (self.states[-1].float() - expected).norm() / expected.norm().clamp_min(1e-6)
        self.relative_error = delta.item()
        if not self.relative_error < 0.01:
            raise RuntimeError(f"Decoder relative error {self.relative_error:.5f} exceeds tolerance")
        self.graph = graph

    def __call__(self, *args, **kwargs):
        x = kwargs.get("inputs_embeds")
        mask = kwargs.get("attention_mask")
        cache = kwargs.get("past_key_values")
        if (self.disabled or args or x is None or not x.is_cuda or x.shape[:2] != (1, 1)
                or mask is None or mask.ndim != 2 or mask.size(1) > self.capacity
                or not isinstance(cache, DynamicCache) or cache.get_seq_length() + 1 != mask.size(1)
                or not kwargs.get("output_hidden_states") or kwargs.get("output_attentions")
                or kwargs.get("position_ids") is None or kwargs.get("cache_position") is None
                or self.decoder.config.sliding_window is not None
                or self.decoder.config._attn_implementation != "sdpa"):
            self.active = None
            return self.original(*args, **kwargs)

        if self.graph is None:
            try:
                with torch.cuda.device(x.device):
                    self._capture(kwargs)
            except RuntimeError as error:
                logging.getLogger(__name__).warning("Using standard Qwen decoder: %s", error)
                self.static = None
                self.disabled = True
                self.active = None
                return self.original(*args, **kwargs)
        if cache is not self.active:
            self._copy_prefix(cache)
        self._update_inputs(kwargs)
        self.graph.replay()
        states = self.states.clone().unbind(0)
        # Expose only populated positions. If the sequence outgrows the graph,
        # ordinary DynamicCache updates can continue from these exact slices.
        length = mask.size(1)
        for layer, fixed in zip(cache.layers, self.static.layers, strict=True):
            layer.keys = fixed.keys[:, :, :length]
            layer.values = fixed.values[:, :, :length]
        return BaseModelOutputWithPast(
            last_hidden_state=states[-1], hidden_states=states, past_key_values=cache
        )

    def close(self):
        self.decoder.forward = self.original
        self.active = None
        self.graph = None

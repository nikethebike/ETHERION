import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import torch

from decoder_graph import DecoderGraph
from predictor_graph import PredictorGraph, predict_codes


class GraphTests(unittest.TestCase):
    def test_cpu_uses_original_and_close_restores_methods(self):
        model = Mock()
        x = torch.zeros(1, 2, 4)
        for cls, method in ((PredictorGraph, "generate"), (DecoderGraph, "forward")):
            original = getattr(model, method)
            graph = cls(model)
            setattr(model, method, graph)
            self.assertIs(graph(inputs_embeds=x), original.return_value)
            original.assert_called_once_with(inputs_embeds=x)
            graph.close()
            self.assertIs(getattr(model, method), original)

    def test_capture_error_is_not_retried_on_every_frame(self):
        model = Mock()
        graph = PredictorGraph(model)
        x = torch.zeros(1, 2, 4)
        with patch.object(graph, "_supported", return_value=True), patch.object(
            graph, "_capture", side_effect=RuntimeError("unavailable")
        ) as capture, self.assertLogs("predictor_graph", level="WARNING"):
            for _ in range(2):
                graph(inputs_embeds=x)
        self.assertEqual(model.generate.call_count, 2)
        capture.assert_called_once()

    def test_predictor_preserves_causal_order_and_cache(self):
        cache = object()
        x = torch.zeros(1, 2, 4)

        def forward(**kwargs):
            step = kwargs["generation_steps"]
            self.assertIs(kwargs["past_key_values"], cache if step else None)
            if step == 0:
                self.assertIs(kwargs["inputs_embeds"], x)
            else:
                self.assertEqual(kwargs["input_ids"].item(), step - 1)
            logits = torch.zeros(1, 1, 16)
            logits[0, 0, step] = 100
            return SimpleNamespace(logits=logits, past_key_values=cache)

        for sample in (False, True):
            codes = predict_codes(forward, x, 15, 0.9, 1, sample)
            self.assertEqual(codes.tolist(), [list(range(15))])

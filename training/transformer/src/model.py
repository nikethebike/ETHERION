from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F

from config import TransformerConfig


class CausalSelfAttention(nn.Module):
    def __init__(self, config: TransformerConfig):
        super().__init__()

        self.n_head = config.n_head
        self.n_embd = config.n_embd
        self.dropout = config.dropout

        self.qkv = nn.Linear(config.n_embd, 3 * config.n_embd)
        self.proj = nn.Linear(config.n_embd, config.n_embd)

        self.attn_dropout = nn.Dropout(config.dropout)
        self.resid_dropout = nn.Dropout(config.dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        batch, sequence, channels = x.shape

        q, k, v = self.qkv(x).split(self.n_embd, dim=2)

        head_dim = channels // self.n_head

        q = q.view(batch, sequence, self.n_head, head_dim).transpose(1, 2)
        k = k.view(batch, sequence, self.n_head, head_dim).transpose(1, 2)
        v = v.view(batch, sequence, self.n_head, head_dim).transpose(1, 2)

        y = F.scaled_dot_product_attention(
            q,
            k,
            v,
            is_causal=True,
            dropout_p=self.dropout if self.training else 0.0,
        )

        y = y.transpose(1, 2).contiguous().view(
            batch, sequence, channels
        )

        return self.resid_dropout(self.proj(y))


class FeedForward(nn.Module):
    def __init__(self, config: TransformerConfig):
        super().__init__()

        self.network = nn.Sequential(
            nn.Linear(config.n_embd, 4 * config.n_embd),
            nn.GELU(),
            nn.Linear(4 * config.n_embd, config.n_embd),
            nn.Dropout(config.dropout),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.network(x)


class TransformerBlock(nn.Module):
    def __init__(self, config: TransformerConfig):
        super().__init__()

        self.ln_1 = nn.LayerNorm(config.n_embd)
        self.attention = CausalSelfAttention(config)

        self.ln_2 = nn.LayerNorm(config.n_embd)
        self.feed_forward = FeedForward(config)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.attention(self.ln_1(x))
        x = x + self.feed_forward(self.ln_2(x))
        return x


class EtherionTransformer(nn.Module):
    def __init__(self, config: TransformerConfig):
        super().__init__()

        config.validate()
        self.config = config

        self.token_embedding = nn.Embedding(
            config.vocab_size,
            config.n_embd,
        )

        self.position_embedding = nn.Embedding(
            config.block_size,
            config.n_embd,
        )

        self.dropout = nn.Dropout(config.dropout)

        self.blocks = nn.Sequential(
            *[TransformerBlock(config) for _ in range(config.n_layer)]
        )

        self.final_norm = nn.LayerNorm(config.n_embd)

        self.lm_head = nn.Linear(
            config.n_embd,
            config.vocab_size,
            bias=False,
        )

        self.apply(self._initialize_weights)

        # Share input and output embedding weights.
        self.lm_head.weight = self.token_embedding.weight

    @staticmethod
    def _initialize_weights(module: nn.Module):
        if isinstance(module, (nn.Linear, nn.Embedding)):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

            if isinstance(module, nn.Linear) and module.bias is not None:
                nn.init.zeros_(module.bias)

    def forward(
        self,
        input_ids: torch.Tensor,
        targets: torch.Tensor | None = None,
    ) -> tuple[torch.Tensor, torch.Tensor | None]:

        if input_ids.ndim != 2:
            raise ValueError("input_ids must have shape [batch, sequence]")

        batch, sequence = input_ids.shape

        if sequence > self.config.block_size:
            raise ValueError(
                f"Sequence length {sequence} exceeds "
                f"block size {self.config.block_size}"
            )

        if input_ids.numel() > 0:
            if input_ids.min() < 0 or input_ids.max() >= self.config.vocab_size:
                raise ValueError("input_ids contain invalid token IDs")

        positions = torch.arange(
            sequence,
            device=input_ids.device,
        )

        x = self.token_embedding(input_ids)
        x = x + self.position_embedding(positions)

        x = self.dropout(x)
        x = self.blocks(x)
        x = self.final_norm(x)

        logits = self.lm_head(x)

        loss = None

        if targets is not None:
            if targets.shape != input_ids.shape:
                raise ValueError("targets must have the same shape as input_ids")

            loss = F.cross_entropy(
                logits[:, :-1, :].contiguous().view(
                    -1, self.config.vocab_size
                ),
                targets[:, 1:].contiguous().view(-1),
            )

        return logits, loss

    def count_parameters(self) -> int:
        return sum(
            parameter.numel()
            for parameter in self.parameters()
            if parameter.requires_grad
        )

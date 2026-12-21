from dataclasses import dataclass


@dataclass
class TransformerConfig:
    vocab_size: int = 16000
    block_size: int = 1024
    n_layer: int = 6
    n_head: int = 8
    n_embd: int = 512
    dropout: float = 0.1

    def validate(self):
        if self.vocab_size <= 0:
            raise ValueError("vocab_size must be positive")

        if self.block_size <= 0:
            raise ValueError("block_size must be positive")

        if self.n_layer <= 0:
            raise ValueError("n_layer must be positive")

        if self.n_head <= 0 or self.n_embd <= 0:
            raise ValueError("n_head and n_embd must be positive")

        if self.n_embd % self.n_head != 0:
            raise ValueError("n_embd must be divisible by n_head")

        if not 0.0 <= self.dropout < 1.0:
            raise ValueError("dropout must be in [0, 1)")

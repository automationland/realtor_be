"""Sentence Transformers adapter for Vietnamese FAQ embeddings."""

from dataclasses import dataclass
from functools import cached_property

from app.infrastructure.config import get_settings


@dataclass
class SentenceTransformerEmbedder:
    model_name: str | None = None
    device: str | None = None
    batch_size: int | None = None

    def __post_init__(self) -> None:
        settings = get_settings()
        self.model_name = self.model_name or settings.embedding_model
        self.device = self.device or settings.embedding_device
        self.batch_size = self.batch_size or settings.embedding_batch_size

    @cached_property
    def model(self):
        from sentence_transformers import SentenceTransformer

        revision = get_settings().embedding_model_revision or None
        return SentenceTransformer(self.model_name, device=self.device, revision=revision)

    @property
    def dimension(self) -> int:
        return int(self.model.get_sentence_embedding_dimension())

    @property
    def revision(self) -> str:
        configured = get_settings().embedding_model_revision
        if configured:
            return configured
        for module in self.model._modules.values():
            config = getattr(getattr(module, 'auto_model', None), 'config', None)
            commit = getattr(config, '_commit_hash', None)
            if commit:
                return str(commit)
        return 'unresolved'

    @property
    def max_sequence_length(self) -> int:
        return int(self.model.max_seq_length)

    def validate_lengths(self, texts: list[str]) -> None:
        tokenizer = next(
            module.tokenizer
            for module in self.model._modules.values()
            if getattr(module, 'tokenizer', None) is not None
        )
        tokenized = tokenizer(texts, add_special_tokens=True, truncation=False, padding=False)['input_ids']
        lengths = max(map(len, tokenized), default=0)
        if lengths > self.max_sequence_length:
            raise ValueError(
                f'Embedding batch token length {lengths} exceeds model limit {self.max_sequence_length}; '
                'split or review the source text instead of silently truncating it.'
            )

    def encode(self, texts: list[str]) -> list[list[float]]:
        self.validate_lengths(texts)
        vectors = self.model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vectors.tolist()

"""
Embedding Service Module
=========================

Service for generating embeddings using Vietnamese_Embedding model.

Features:
  - Lazy loading of embedding model
  - Batch encoding with progress tracking
  - Support for multiple embedding models
  - Automatic dimension detection
"""

import logging
import os
from typing import List, Optional, Union
import numpy as np
from dotenv import load_dotenv

load_dotenv()

# Configure logger
logger = logging.getLogger("embedding_service")
logger.setLevel(logging.INFO)

class EmbeddingService:
    """
    Service for generating text embeddings.
    
    Default model: AITeamVN/Vietnamese_Embedding (1024 dimensions)
    
    Usage:
        service = EmbeddingService()
        embeddings = service.encode(["text 1", "text 2"])
    """
    
    def __init__(
        self, 
        model_name: Optional[str] = None,
        device: Optional[str] = None,
        max_seq_length: int = 2048,
        batch_size: int = 32
    ):
        """
        Initialize Embedding Service.
        
        Args:
            model_name: HuggingFace model name (default: from env EMBEDDING_MODEL)
            device: Device to use ("cuda" or "cpu"). Auto-detect if None.
            max_seq_length: Maximum sequence length
            batch_size: Batch size for encoding
        """
        self.model_name = model_name or os.getenv("EMBEDDING_MODEL", "AITeamVN/Vietnamese_Embedding")
        self.max_seq_length = max_seq_length
        self.batch_size = batch_size
        
        # Auto-detect device
        if device is None:
            import torch
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device
        
        # Lazy loading - model will be loaded on first use
        self._model = None
        self._vector_dim = None
        
        logger.info(f"Initialized EmbeddingService with model: {model_name}")
        logger.info(f"Device: {self.device}")
    
    @property
    def model(self):
        """Lazy load model on first access."""
        if self._model is None:
            self._load_model()
        return self._model
    
    @property
    def vector_dimension(self) -> int:
        """Get embedding vector dimension."""
        if self._vector_dim is None:
            # Load model to get dimension
            _ = self.model
        return self._vector_dim
    
    def _load_model(self):
        """Load embedding model from HuggingFace."""
        try:
            from sentence_transformers import SentenceTransformer
            
            logger.info(f"Loading model: {self.model_name}...")
            self._model = SentenceTransformer(self.model_name, device=self.device)
            self._model.max_seq_length = self.max_seq_length
            
            # Get vector dimension
            test_embedding = self._model.encode(["test"], show_progress_bar=False)
            self._vector_dim = test_embedding.shape[1]
            
            logger.info(f"✓ Model loaded successfully")
            logger.info(f"  - Vector dimension: {self._vector_dim}")
            logger.info(f"  - Max sequence length: {self.max_seq_length}")
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise e
    
    def encode(
        self, 
        texts: Union[str, List[str]], 
        batch_size: Optional[int] = None,
        show_progress: bool = False,
        normalize: bool = False
    ) -> np.ndarray:
        """
        Encode texts to embeddings.
        
        Args:
            texts: Single text or list of texts
            batch_size: Batch size (uses default if None)
            show_progress: Show progress bar
            normalize: Normalize embeddings to unit length
            
        Returns:
            Numpy array of embeddings, shape (n_texts, vector_dim)
        """
        # Handle single text
        if isinstance(texts, str):
            texts = [texts]
        
        if not texts:
            return np.array([])
        
        # Use default batch size if not specified
        if batch_size is None:
            batch_size = self.batch_size
        
        try:
            logger.info(f"Encoding {len(texts)} texts...")
            
            embeddings = self.model.encode(
                texts,
                batch_size=batch_size,
                show_progress_bar=show_progress,
                normalize_embeddings=normalize,
                convert_to_numpy=True
            )
            
            logger.info(f"✓ Generated embeddings shape: {embeddings.shape}")
            return embeddings
            
        except Exception as e:
            logger.error(f"Error encoding texts: {e}")
            raise e
    
    def encode_batch(
        self,
        texts: List[str],
        batch_size: Optional[int] = None,
        show_progress: bool = True
    ) -> np.ndarray:
        """
        Encode texts in batches with progress tracking.
        
        Args:
            texts: List of texts
            batch_size: Batch size
            show_progress: Show progress bar
            
        Returns:
            Numpy array of embeddings
        """
        return self.encode(
            texts=texts,
            batch_size=batch_size,
            show_progress=show_progress
        )
    
    def compute_similarity(
        self,
        query: Union[str, np.ndarray],
        documents: Union[List[str], np.ndarray],
        top_k: Optional[int] = None
    ) -> np.ndarray:
        """
        Compute similarity between query and documents.
        
        Args:
            query: Query text or embedding
            documents: List of document texts or embeddings
            top_k: Return only top k results (optional)
            
        Returns:
            Similarity scores (dot product)
        """
        # Encode if needed
        if isinstance(query, str):
            query_emb = self.encode(query)
        else:
            query_emb = query
        
        if isinstance(documents, list) and len(documents) > 0 and isinstance(documents[0], str):
            doc_embs = self.encode(documents)
        else:
            doc_embs = documents
        
        # Compute dot product similarity
        similarities = query_emb @ doc_embs.T
        
        # Get top k if specified
        if top_k is not None and top_k < len(similarities[0]):
            top_indices = np.argsort(similarities[0])[::-1][:top_k]
            return similarities[0][top_indices]
        
        return similarities[0]
    
    def get_model_info(self) -> dict:
        """
        Get model information.
        
        Returns:
            Dict with model details
        """
        return {
            "model_name": self.model_name,
            "vector_dimension": self.vector_dimension,
            "max_seq_length": self.max_seq_length,
            "device": self.device,
            "batch_size": self.batch_size
        }


# Singleton instance for reuse
_embedding_service_instance = None

def get_embedding_service(
    model_name: str = "AITeamVN/Vietnamese_Embedding",
    **kwargs
) -> EmbeddingService:
    """
    Get or create singleton EmbeddingService instance.
    
    Args:
        model_name: Model name
        **kwargs: Additional arguments for EmbeddingService
        
    Returns:
        EmbeddingService instance
    """
    global _embedding_service_instance
    
    if _embedding_service_instance is None:
        _embedding_service_instance = EmbeddingService(model_name=model_name, **kwargs)
    
    return _embedding_service_instance

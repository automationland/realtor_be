"""
Embedding Service Module
=========================

Service for generating embeddings using Vietnamese_Embedding model.

Features:
  - Lazy loading of embedding model
  - Batch encoding with progress tracking
  - Support for multiple embedding models
  - Automatic dimension detection
  - Thread-safe singleton and initialization
"""

import logging
import os
import threading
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
        
        # Auto-detect device safely
        if device is None:
            try:
                import torch
                self.device = "cuda" if torch.cuda.is_available() else "cpu"
            except ImportError:
                logger.warning("Torch not found, defaulting to cpu")
                self.device = "cpu"
            except Exception as e:
                logger.warning(f"Error detecting device: {e}, defaulting to cpu")
                self.device = "cpu"
        else:
            self.device = device
        
        # Lazy loading - model will be loaded on first use
        self._model = None
        self._vector_dim = None
        self._lock = threading.Lock()
        
        logger.info(f"Initialized EmbeddingService with model: {self.model_name}")
        logger.info(f"Device: {self.device}")
    
    @property
    def model(self):
        """Lazy load model on first access (Thread-safe)."""
        if self._model is None:
            with self._lock:
                if self._model is None:  # Double-check locking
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
        
        # Validate and truncate inputs
        cleaned_texts = []
        for text in texts:
            if not isinstance(text, str):
                text = str(text)
            # Simple truncation if extremely long (heuristic)
            # Real truncation happens in model.encode, but this avoids OOM for massive strings
            if len(text) > self.max_seq_length * 10: 
                text = text[:self.max_seq_length * 10]
            cleaned_texts.append(text)
        
        # Use default batch size if not specified
        if batch_size is None:
            batch_size = self.batch_size
        
        try:
            # Reduce log verbosity - only log if batch is large
            if len(cleaned_texts) > 100:
                logger.info(f"Encoding {len(cleaned_texts)} texts...")
            else:
                logger.debug(f"Encoding {len(cleaned_texts)} texts...")
            
            embeddings = self.model.encode(
                cleaned_texts,
                batch_size=batch_size,
                show_progress_bar=show_progress,
                normalize_embeddings=normalize,
                convert_to_numpy=True
            )
            
            # Ensure return type is always numpy array
            if not isinstance(embeddings, np.ndarray):
                embeddings = np.array(embeddings)
                
            return embeddings
            
        except Exception as e:
            logger.error(f"Error encoding texts: {e}")
            raise e

    def encode_as_list(
        self, 
        texts: Union[str, List[str]], 
        **kwargs
    ) -> List[List[float]]:
        """
        Encode texts and return as Python list.
        Helper method for JSON serialization.
        """
        embeddings = self.encode(texts, **kwargs)
        return embeddings.tolist()
    
    def encode_batch(
        self,
        texts: List[str],
        batch_size: Optional[int] = None,
        show_progress: bool = False # Changed default to False for server env
    ) -> np.ndarray:
        """
        Encode texts in batches.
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
        """
        # Encode if needed
        if isinstance(query, str):
            query_emb = self.encode(query)
        else:
            query_emb = query
        
        # Ensure query is 2D for matrix multiplication (1, dim)
        if len(query_emb.shape) == 1:
            query_emb = query_emb.reshape(1, -1)
        
        if isinstance(documents, list):
            if len(documents) > 0 and isinstance(documents[0], str):
                doc_embs = self.encode(documents)
            else:
                # Handle empty list or list of non-strings
                if not documents:
                    return np.array([])
                doc_embs = np.array(documents)
        else:
            doc_embs = documents
            
        # Compute dot product similarity
        similarities = query_emb @ doc_embs.T
        
        # Flatten result to 1D array of scores
        scores = similarities[0]
        
        # Get top k if specified
        if top_k is not None and top_k < len(scores):
            top_indices = np.argsort(scores)[::-1][:top_k]
            return scores[top_indices]
        
        return scores
    
    def get_model_info(self) -> dict:
        """Get model information."""
        return {
            "model_name": self.model_name,
            "vector_dimension": self.vector_dimension,
            "max_seq_length": self.max_seq_length,
            "device": self.device,
            "batch_size": self.batch_size
        }


# Singleton instance for reuse
_embedding_service_instance = None
_service_lock = threading.Lock()

def get_embedding_service(
    model_name: Optional[str] = None,
    **kwargs
) -> EmbeddingService:
    """
    Get or create singleton EmbeddingService instance (Thread-safe).
    
    Args:
        model_name: Model name (optional, overrides env)
        **kwargs: Additional arguments for EmbeddingService
        
    Returns:
        EmbeddingService instance
    """
    global _embedding_service_instance
    
    if _embedding_service_instance is None:
        with _service_lock:
            if _embedding_service_instance is None: # Double-check locking
                _embedding_service_instance = EmbeddingService(model_name=model_name, **kwargs)
    
    return _embedding_service_instance
embedding_service = get_embedding_service()

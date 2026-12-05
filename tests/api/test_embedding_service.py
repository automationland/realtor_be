#!/usr/bin/env python3
"""
Unit tests for EmbeddingService - Text embedding generation.

Usage:
    cd backend
    python -m tests.test_embedding_service
"""

import os
import sys
import io
import numpy as np

# Fix encoding for Windows console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add backend to path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

from app.infrastructure.embeddings.property_catalog import get_embedding_service


class TestEmbeddingService:
    """Test cases for EmbeddingService."""

    def __init__(self):
        self.embedding_service = get_embedding_service()
        self.results = []

    def test_encode_single_text(self):
        """Test encoding a single text."""
        text = "căn hộ 2 phòng ngủ"
        result = self.embedding_service.encode([text])
        
        if result is None:
            return False, "encode() returned None"
        
        if len(result) != 1:
            return False, f"Expected 1 embedding, got {len(result)}"
        
        if len(result[0]) != self.embedding_service.vector_dimension:
            return False, f"Expected dimension {self.embedding_service.vector_dimension}, got {len(result[0])}"
        
        return True, f"Single text encoded to {len(result[0])}-dim vector"

    def test_encode_batch(self):
        """Test batch encoding multiple texts."""
        texts = [
            "căn hộ 2 phòng ngủ Quận 7",
            "nhà phố Thủ Đức",
            "biệt thự Quận 2",
        ]
        
        result = self.embedding_service.encode_batch(texts)
        
        if result is None:
            return False, "encode_batch() returned None"
        
        if len(result) != len(texts):
            return False, f"Expected {len(texts)} embeddings, got {len(result)}"
        
        return True, f"Batch of {len(texts)} texts encoded successfully"

    def test_vector_dimension(self):
        """Test that vector dimension is valid (model-dependent)."""
        actual_dim = self.embedding_service.vector_dimension
        
        # AITeamVN/Vietnamese_Embedding uses 1024 dimensions
        # Other models may use 768, 384, etc.
        valid_dimensions = [384, 512, 768, 1024]
        
        if actual_dim not in valid_dimensions:
            return False, f"Unexpected dimension {actual_dim}, expected one of {valid_dimensions}"
        
        return True, f"Vector dimension: {actual_dim}"

    def test_embedding_similarity(self):
        """Test that similar texts have similar embeddings."""
        text1 = "căn hộ 2 phòng ngủ giá 3 tỷ"
        text2 = "apartment 2 bedroom price 3 billion"  # Similar meaning
        text3 = "xe hơi Toyota màu đỏ"  # Completely different
        
        embeddings = self.embedding_service.encode([text1, text2, text3])
        
        # Calculate cosine similarity
        def cosine_sim(a, b):
            return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
        
        sim_12 = cosine_sim(embeddings[0], embeddings[1])
        sim_13 = cosine_sim(embeddings[0], embeddings[2])
        
        # Similar texts should have higher similarity
        if sim_12 <= sim_13:
            return False, f"Expected sim(text1, text2) > sim(text1, text3), got {sim_12:.3f} <= {sim_13:.3f}"
        
        return True, f"Similarity check passed: similar={sim_12:.3f}, different={sim_13:.3f}"

    def test_empty_text(self):
        """Test handling of empty text."""
        try:
            result = self.embedding_service.encode([""])
            # Should still return a vector (models handle empty strings differently)
            if result is not None and len(result) == 1:
                return True, "Empty text handled gracefully"
            return False, "Empty text not handled properly"
        except Exception as e:
            return False, f"Exception on empty text: {e}"

    def test_model_info(self):
        """Test getting model information."""
        info = self.embedding_service.get_model_info()
        
        required_fields = ["model_name", "vector_dimension", "device"]
        missing = [f for f in required_fields if f not in info]
        
        if missing:
            return False, f"Missing fields in model info: {missing}"
        
        return True, f"Model: {info['model_name']}, dim: {info['vector_dimension']}"

    def run_all_tests(self):
        """Run all tests and collect results."""
        tests = [
            ("Single text encoding", self.test_encode_single_text),
            ("Batch encoding", self.test_encode_batch),
            ("Vector dimension", self.test_vector_dimension),
            ("Embedding similarity", self.test_embedding_similarity),
            ("Empty text handling", self.test_empty_text),
            ("Model info", self.test_model_info),
        ]
        
        for name, test_func in tests:
            try:
                passed, message = test_func()
                self.results.append((name, passed, message))
            except Exception as e:
                self.results.append((name, False, str(e)))
        
        return self.results


def main():
    print("=" * 60)
    print("Testing EmbeddingService")
    print("=" * 60)
    
    test_suite = TestEmbeddingService()
    results = test_suite.run_all_tests()
    
    print("\nTest Results:")
    print("-" * 60)
    
    all_passed = True
    for name, passed, message in results:
        status = "PASS ✓" if passed else "FAIL ✗"
        print(f"  {name}: {status}")
        if message:
            print(f"    → {message}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("All EmbeddingService tests passed! ✓")
    else:
        print("Some tests failed! ✗")
        sys.exit(1)


if __name__ == "__main__":
    main()

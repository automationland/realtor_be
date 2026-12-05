class NLUException(Exception):
    """Base exception for NLU processing"""
    def __init__(self, message: str, error_code: str = "NLU_ERROR"):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)

class TokenizationError(NLUException):
    """Raised when tokenization fails"""
    def __init__(self, message: str):
        super().__init__(message, "TOKENIZATION_ERROR")

class IntentClassificationError(NLUException):
    """Raised when intent classification fails"""
    def __init__(self, message: str):
        super().__init__(message, "INTENT_CLASSIFICATION_ERROR")

class PayloadExtractionError(NLUException):
    """Raised when payload extraction fails"""
    def __init__(self, message: str):
        super().__init__(message, "PAYLOAD_EXTRACTION_ERROR")

class APIError(NLUException):
    """Raised when external API calls fail"""
    def __init__(self, message: str, service: str):
        super().__init__(f"{service} API Error: {message}", "API_ERROR")
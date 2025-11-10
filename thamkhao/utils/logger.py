"""
Logger - Logging utilities

Provides structured logging for the application
"""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# Create logs directory if it doesn't exist
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

def setup_logger(
    name: str = "real_estate_ai",
    level: str = "INFO",
    log_to_file: bool = True
) -> logging.Logger:
    """
    Setup logger with console and file handlers
    
    Args:
        name: Logger name
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_to_file: Whether to log to file
        
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    # Prevent duplicate handlers
    if logger.handlers:
        return logger
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler
    if log_to_file:
        log_file = logs_dir / f"{name}_{datetime.now().strftime('%Y%m%d')}.log"
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger

# Create default logger instance
default_logger = setup_logger()

def log_request(
    endpoint: str,
    user_id: str,
    message: str,
    response_time: Optional[float] = None
):
    """
    Log API request
    
    Args:
        endpoint: API endpoint
        user_id: User identifier
        message: Request message
        response_time: Response time in seconds
    """
    log_msg = f"[REQUEST] {endpoint} | User: {user_id} | Message: {message[:100]}"
    if response_time:
        log_msg += f" | Response time: {response_time:.3f}s"
    
    default_logger.info(log_msg)

def log_error(
    component: str,
    error: Exception,
    context: Optional[dict] = None
):
    """
    Log error with context
    
    Args:
        component: Component where error occurred
        error: Exception object
        context: Additional context information
    """
    log_msg = f"[ERROR] {component} | Error: {str(error)}"
    if context:
        log_msg += f" | Context: {context}"
    
    default_logger.error(log_msg, exc_info=True)

def log_nlu_processing(
    message: str,
    intent: str,
    confidence: float,
    slots: dict
):
    """
    Log NLU processing result
    
    Args:
        message: Original message
        intent: Detected intent
        confidence: Confidence score
        slots: Extracted slots
    """
    log_msg = (
        f"[NLU] Message: {message[:100]} | "
        f"Intent: {intent} ({confidence:.2f}) | "
        f"Slots: {slots}"
    )
    default_logger.debug(log_msg)

def log_search(
    user_id: str,
    filters: dict,
    results_count: int,
    execution_time: float
):
    """
    Log search operation
    
    Args:
        user_id: User identifier
        filters: Applied filters
        results_count: Number of results
        execution_time: Search execution time
    """
    log_msg = (
        f"[SEARCH] User: {user_id} | "
        f"Filters: {filters} | "
        f"Results: {results_count} | "
        f"Time: {execution_time:.3f}s"
    )
    default_logger.info(log_msg)

def log_conversation(
    user_id: str,
    session_id: str,
    role: str,
    message: str
):
    """
    Log conversation message
    
    Args:
        user_id: User identifier
        session_id: Session identifier
        role: Message role (user/assistant)
        message: Message content
    """
    log_msg = (
        f"[CONVERSATION] User: {user_id} | "
        f"Session: {session_id} | "
        f"Role: {role} | "
        f"Message: {message[:200]}"
    )
    default_logger.debug(log_msg)


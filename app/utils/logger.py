"""
Logger - Logging utilities
"""
import logging
import os


def _configure_root_logger():
	level_name = os.getenv("LOG_LEVEL", "INFO").upper()
	level = getattr(logging, level_name, logging.INFO)

	root = logging.getLogger()
	if not root.handlers:
		handler = logging.StreamHandler()
		fmt = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
		handler.setFormatter(logging.Formatter(fmt))
		root.addHandler(handler)
	root.setLevel(level)


def get_logger(name: str) -> logging.Logger:
	"""Return a configured logger for `name`. Idempotent configuration.

	Example:
		logger = get_logger(__name__)
	"""
	_configure_root_logger()
	return logging.getLogger(name)

LOG_DIR = "logs"
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

def get_logger(name: str) -> logging.Logger:
    """
    Cấu hình logger chuẩn để in ra console và lưu vào file
    """
    logger = logging.getLogger(name)
    
    if logger.hasHandlers():
        return logger
        
    logger.setLevel(logging.INFO)
    logger.propagate = False  # Tắt propagation để tránh duplicate log

    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    file_path = os.path.join(LOG_DIR, "app.log")
    file_handler = RotatingFileHandler(
        file_path, maxBytes=5*1024*1024, backupCount=3, encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger

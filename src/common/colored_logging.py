"""
Colored logging configuration for AIRA project.
Provides colored output for different log levels:
- Red for ERROR and CRITICAL
- Yellow for WARNING
- Default color for INFO and DEBUG
"""

import logging
import sys
from typing import Optional


class ColoredFormatter(logging.Formatter):
    """Custom formatter that adds colors to log messages."""
    
    # ANSI color codes
    COLORS = {
        'RED': '\033[91m',
        'YELLOW': '\033[93m',
        'GREEN': '\033[92m',
        'BLUE': '\033[94m',
        'MAGENTA': '\033[95m',
        'CYAN': '\033[96m',
        'WHITE': '\033[97m',
        'RESET': '\033[0m',
        'BOLD': '\033[1m',
        'UNDERLINE': '\033[4m'
    }
    
    # Color mapping for different log levels
    LEVEL_COLORS = {
        logging.CRITICAL: COLORS['RED'] + COLORS['BOLD'],
        logging.ERROR: COLORS['RED'],
        logging.WARNING: COLORS['YELLOW'],
        logging.INFO: COLORS['RESET'],
        logging.DEBUG: COLORS['RESET']
    }
    
    def __init__(self, fmt: Optional[str] = None, datefmt: Optional[str] = None, use_colors: bool = True):
        super().__init__(fmt, datefmt)
        self.use_colors = use_colors and self._supports_color()
    
    def _supports_color(self) -> bool:
        """Check if the terminal supports color output."""
        # Check if we're in a terminal that supports colors
        return (
            hasattr(sys.stdout, 'isatty') and 
            sys.stdout.isatty() and 
            sys.platform != 'win32'  # Can be enhanced for Windows if needed
        )
    
    def format(self, record: logging.LogRecord) -> str:
        """Format the log record with colors."""
        if not self.use_colors:
            return super().format(record)
        
        # Get the base formatted message
        formatted = super().format(record)
        
        # Apply color based on log level
        color = self.LEVEL_COLORS.get(record.levelno, self.COLORS['RESET'])
        
        # Color the entire message
        colored_message = f"{color}{formatted}{self.COLORS['RESET']}"
        
        return colored_message


def setup_colored_logging(
    level: int = logging.INFO,
    format_string: Optional[str] = None,
    use_colors: bool = True
) -> logging.Logger:
    """
    Set up colored logging for the application.
    
    Args:
        level: Logging level (default: INFO)
        format_string: Custom format string (optional)
        use_colors: Whether to use colored output (default: True)
    
    Returns:
        Configured logger instance
    """
    if format_string is None:
        format_string = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Create colored formatter
    formatter = ColoredFormatter(
        fmt=format_string,
        use_colors=use_colors
    )
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Remove existing handlers to avoid duplicates
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Create console handler with colored formatter
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    
    # Add handler to root logger
    root_logger.addHandler(console_handler)
    
    return root_logger


def get_colored_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """
    Get a colored logger instance for a specific module.
    
    Args:
        name: Logger name (usually __name__)
        level: Logging level (default: INFO)
    
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    return logger


# Convenience functions for common logging scenarios
def log_error(message: str, logger: Optional[logging.Logger] = None):
    """Log an error message in red."""
    if logger is None:
        logger = logging.getLogger(__name__)
    logger.error(message)


def log_warning(message: str, logger: Optional[logging.Logger] = None):
    """Log a warning message in yellow."""
    if logger is None:
        logger = logging.getLogger(__name__)
    logger.warning(message)


def log_info(message: str, logger: Optional[logging.Logger] = None):
    """Log an info message."""
    if logger is None:
        logger = logging.getLogger(__name__)
    logger.info(message)


def log_debug(message: str, logger: Optional[logging.Logger] = None):
    """Log a debug message."""
    if logger is None:
        logger = logging.getLogger(__name__)
    logger.debug(message)


# Initialize colored logging by default when this module is imported
# This ensures all imports get colored logging automatically
if not logging.getLogger().handlers:
    setup_colored_logging()

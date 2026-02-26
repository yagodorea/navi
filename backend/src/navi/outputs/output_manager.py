"""Output manager to coordinate all output handlers."""
from typing import Dict
from .console import ConsoleOutput
from .text_file import TextFileOutput
from .structured_log import StructuredLogOutput
from ..config import Config
from ..utils.logger import get_logger

logger = get_logger(__name__)


class OutputManager:
    """Coordinates all output handlers (console, text file, structured log)."""

    def __init__(self, config: Config):
        """
        Initialize output manager.

        Args:
            config: Application configuration
        """
        self.config = config

        # Initialize all output handlers
        self.console = ConsoleOutput(config.output.console)
        self.text_file = TextFileOutput(config.output.text_file)
        self.structured_log = StructuredLogOutput(config.output.structured_log)

        logger.info("Output manager initialized")

    def open_all(self) -> None:
        """Open all file-based output handlers."""
        self.text_file.open()
        self.structured_log.open()
        logger.info("All output handlers opened")

    def write_all(self, transcription: Dict) -> None:
        """
        Write transcription to all enabled output handlers.

        Args:
            transcription: Transcription result dictionary
        """
        self.console.write(transcription)
        self.text_file.write(transcription)
        self.structured_log.write(transcription)

    def close_all(self) -> None:
        """Close all file-based output handlers."""
        self.console.close()
        self.text_file.close()
        self.structured_log.close()
        logger.info("All output handlers closed")

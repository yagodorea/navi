"""Text file output handler."""
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, TextIO
from ..config import TextFileOutputConfig
from ..utils.logger import get_logger

logger = get_logger(__name__)


class TextFileOutput:
    """Human-readable text file output."""

    def __init__(self, config: TextFileOutputConfig):
        """
        Initialize text file output handler.

        Args:
            config: Text file output configuration
        """
        self.enabled = config.enabled
        self.file_path: Optional[Path] = None
        self.file_handle: Optional[TextIO] = None

        if self.enabled:
            # Resolve path with timestamp
            path_template = config.path
            timestamp_str = datetime.now().strftime('%Y%m%d_%H%M%S')
            path_str = path_template.replace('{timestamp}', timestamp_str)
            self.file_path = Path(path_str)

            logger.info(f"Text file output enabled: {self.file_path}")

    def open(self) -> None:
        """Open output file."""
        if not self.enabled or self.file_handle or self.file_path is None:
            return

        # Create directory if it doesn't exist
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        # Open file in append mode
        self.file_handle = open(self.file_path, 'a', encoding='utf-8')
        logger.info(f"Text file opened: {self.file_path}")

    def write(self, transcription: Dict) -> None:
        """
        Write transcription to file.

        Args:
            transcription: Transcription result dictionary
        """
        if not self.enabled or not self.file_handle:
            return

        timestamp = datetime.fromtimestamp(transcription['timestamp'])
        text = transcription['text'].strip()
        speaker = transcription.get('speaker')

        # Use speaker ID as label if available, otherwise use source
        source = transcription['source_id']
        label = f"Speaker {speaker}" if speaker is not None else source

        if not text:
            return

        # Write transcription line
        line = f"[{timestamp.strftime('%Y-%m-%d %H:%M:%S')}] [{label}] {text}\n"
        self.file_handle.write(line)
        self.file_handle.flush()

    def close(self) -> None:
        """Close output file."""
        if self.file_handle:
            self.file_handle.close()
            self.file_handle = None
            logger.info("Text file closed")

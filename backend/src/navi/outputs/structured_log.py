"""Structured log output handler (JSONL format)."""
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, TextIO
from ..config import StructuredLogOutputConfig
from ..utils.logger import get_logger

logger = get_logger(__name__)


class StructuredLogOutput:
    """JSON/JSONL structured log output with Deepgram metadata."""

    def __init__(self, config: StructuredLogOutputConfig):
        """
        Initialize structured log output handler.

        Args:
            config: Structured log output configuration
        """
        self.enabled = config.enabled
        self.format = config.format
        self.file_path: Optional[Path] = None
        self.file_handle: Optional[TextIO] = None

        if self.enabled:
            # Resolve path with timestamp
            path_template = config.path
            timestamp_str = datetime.now().strftime('%Y%m%d_%H%M%S')
            path_str = path_template.replace('{timestamp}', timestamp_str)
            self.file_path = Path(path_str)

            logger.info(f"Structured log output enabled: {self.file_path}")

    def open(self) -> None:
        """Open output file."""
        if not self.enabled or self.file_handle or self.file_path is None:
            return

        # Create directory if it doesn't exist
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        # Open file in append mode
        self.file_handle = open(self.file_path, 'a', encoding='utf-8')
        logger.info(f"Structured log file opened: {self.file_path}")

    def write(self, transcription: Dict) -> None:
        """
        Write transcription to structured log with Deepgram metadata.

        Args:
            transcription: Transcription result dictionary
        """
        if not self.enabled or not self.file_handle:
            return

        # Build record with Deepgram metadata
        record = {
            'timestamp': transcription['timestamp'],
            'timestamp_iso': datetime.fromtimestamp(
                transcription['timestamp']
            ).isoformat(),
            'source_id': transcription['source_id'],
            'text': transcription['text'].strip(),
            'speaker': transcription.get('speaker'),
            'is_final': transcription.get('is_final', True),
            'words': transcription.get('words', [])  # Word-level timestamps and speaker info
        }

        if record['text']:
            # Write as JSONL (one JSON object per line)
            self.file_handle.write(json.dumps(record) + '\n')
            self.file_handle.flush()

    def close(self) -> None:
        """Close output file."""
        if self.file_handle:
            self.file_handle.close()
            self.file_handle = None
            logger.info("Structured log file closed")

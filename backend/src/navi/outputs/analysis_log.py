"""JSON log output handler for LLM analysis results."""
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, TextIO
from ..config import LLMAnalysisConfig
from ..utils.logger import get_logger

logger = get_logger(__name__)


class AnalysisLogOutput:
    """JSONL log output for LLM analysis results."""

    def __init__(self, config: LLMAnalysisConfig):
        """
        Initialize analysis log output handler.

        Args:
            config: LLM analysis configuration
        """
        self.enabled = config.save_to_file
        self.file_path: Optional[Path] = None
        self.file_handle: Optional[TextIO] = None

        if self.enabled:
            # Resolve path with timestamp
            path_template = config.analysis_log_path
            timestamp_str = datetime.now().strftime('%Y%m%d_%H%M%S')
            path_str = path_template.replace('{timestamp}', timestamp_str)
            self.file_path = Path(path_str)

            logger.info(f"Analysis log output enabled: {self.file_path}")

    def open(self) -> None:
        """Open output file."""
        if not self.enabled or self.file_handle or self.file_path is None:
            return

        # Create directory if it doesn't exist
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        # Open file in append mode
        self.file_handle = open(self.file_path, 'a', encoding='utf-8')
        logger.info(f"Analysis log file opened: {self.file_path}")

    def write(self, analysis: Dict) -> None:
        """
        Write analysis to JSONL log.

        Args:
            analysis: Analysis dict from LLM
        """
        if not self.enabled or not self.file_handle:
            return

        try:
            # Add ISO timestamp
            if 'timestamp' in analysis:
                analysis['timestamp_iso'] = datetime.fromtimestamp(
                    analysis['timestamp']
                ).isoformat()

            # Write as JSONL (one JSON object per line)
            self.file_handle.write(json.dumps(analysis) + '\n')
            self.file_handle.flush()

        except Exception as e:
            logger.error(f"Error writing analysis log: {e}", exc_info=True)

    def close(self) -> None:
        """Close output file."""
        if self.file_handle:
            self.file_handle.close()
            self.file_handle = None
            logger.info("Analysis log file closed")

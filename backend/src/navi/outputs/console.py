"""Console output handler."""
from datetime import datetime
from typing import Dict
from colorama import Fore, Style, init
from ..config import ConsoleOutputConfig
from ..utils.logger import get_logger

logger = get_logger(__name__)

# Initialize colorama
init(autoreset=True)


class ConsoleOutput:
    """Real-time console output with color coding."""

    def __init__(self, config: ConsoleOutputConfig):
        """
        Initialize console output handler.

        Args:
            config: Console output configuration
        """
        self.enabled = config.enabled
        self.show_timestamps = config.show_timestamps
        self.color_by_source = config.color_by_source
        # Single audio color for aggregate device
        self.audio_color = getattr(Fore, config.audio_color.upper(), Fore.CYAN)

        if self.enabled:
            logger.info("Console output enabled")

    def write(self, transcription: Dict) -> None:
        """
        Write transcription to console.

        Args:
            transcription: Transcription result dictionary
        """
        if not self.enabled:
            return

        timestamp = datetime.fromtimestamp(transcription['timestamp'])
        text = transcription['text'].strip()
        speaker = transcription.get('speaker')

        # Use speaker ID as label if available, otherwise use source
        source = transcription['source_id']
        if speaker is not None:
            label = f"Speaker {speaker}"
        else:
            label = source.upper()

        if not text:
            return

        # Format output
        prefix = f"[{timestamp.strftime('%H:%M:%S')}]" if self.show_timestamps else ""
        source_label = f"[{label}]"

        # Apply color and print
        output = f"{self.audio_color}{prefix} {source_label} {text}{Style.RESET_ALL}"
        print(output, flush=True)

    def close(self) -> None:
        """Close console output (no-op for console)."""
        pass

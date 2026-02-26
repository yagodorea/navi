"""WebSocket audio source for service mode."""
import numpy as np
from typing import Callable

from ..utils.logger import get_logger

logger = get_logger(__name__)


class WebSocketAudioSource:
    """
    Processes audio bytes received via WebSocket.

    Converts raw PCM int16 bytes to float32 numpy arrays and
    forwards them to the transcription engine callback.
    """

    def __init__(
        self,
        sample_rate: int,
        callback: Callable[[np.ndarray, str], None]
    ):
        """
        Initialize WebSocket audio source.

        Args:
            sample_rate: Expected audio sample rate in Hz
            callback: Function to call with audio data (data, source_id)
        """
        self.sample_rate = sample_rate
        self.callback = callback
        self.source_id = "audio"
        self._bytes_processed = 0

    def process_audio_bytes(self, audio_bytes: bytes) -> None:
        """
        Process raw audio bytes and forward to callback.

        Args:
            audio_bytes: Raw PCM int16 audio data
        """
        if not audio_bytes:
            return

        try:
            # Convert bytes to numpy array (int16 -> float32 normalized to [-1, 1])
            audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
            audio_float32 = audio_int16.astype(np.float32) / 32767.0

            self._bytes_processed += len(audio_bytes)

            # Forward to transcription engine
            self.callback(audio_float32, self.source_id)

        except Exception as e:
            logger.error(f"Error processing audio bytes: {e}")

    def get_bytes_processed(self) -> int:
        """Get total bytes processed."""
        return self._bytes_processed

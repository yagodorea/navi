"""Audio manager for aggregate device capture."""
from typing import Callable
import numpy as np
from .audio_input import AudioInput
from ..config import Config
from ..utils.logger import get_logger

logger = get_logger(__name__)


class AudioManager:
    """Manages audio capture from an aggregate device (microphone + system audio mixed)."""

    def __init__(self, config: Config, audio_callback: Callable[[np.ndarray, str], None]):
        """
        Initialize audio manager.

        Args:
            config: Application configuration
            audio_callback: Callback function to receive audio data (audio, source_id)
        """
        self.config = config
        self.audio_callback = audio_callback

        # Initialize audio capture from aggregate device (auto-detects device and settings)
        self.audio_capture = AudioInput(
            chunk_size=config.audio.device.chunk_size,
            callback=self._audio_callback
        )

        logger.info("Audio manager initialized for aggregate device")

    def get_sample_rate(self) -> int:
        """Get the detected sample rate from audio capture."""
        return self.audio_capture.sample_rate

    def _audio_callback(self, audio: np.ndarray, _source_id: str) -> None:
        """
        Callback for audio data.

        Args:
            audio: Audio data
            _source_id: Source identifier (unused, always "audio")
        """
        # Pass to transcription callback (source_id is always "audio" for aggregate device)
        self.audio_callback(audio, "audio")

    def start_all(self) -> None:
        """Start audio capture."""
        logger.info("Starting audio capture from aggregate device")

        self.audio_capture.start()

        if self.audio_capture.is_running():
            logger.info("Audio capture active")
            print("🎤 Audio capture started (aggregate device: microphone + system audio)")
        else:
            logger.warning("Audio capture failed to start")
            print("⚠️  Audio capture failed to start")

    def stop_all(self) -> None:
        """Stop audio capture gracefully."""
        logger.info("Stopping audio capture")

        self.audio_capture.stop()

        logger.info("Audio capture stopped")

    def toggle_pause(self) -> bool:
        """
        Toggle pause state of audio capture.

        Returns:
            True if now paused, False if now resumed
        """
        return self.audio_capture.toggle_pause()

    def is_paused(self) -> bool:
        """Check if audio capture is paused."""
        return self.audio_capture.is_paused()

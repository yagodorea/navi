"""Audio input capture for aggregate device."""
import sounddevice as sd
import numpy as np
from typing import Callable, Optional, Any
from ..utils.logger import get_logger

logger = get_logger(__name__)


class AudioInput:
    """Captures audio from an input device (aggregate device with microphone + system audio)."""

    def __init__(
        self,
        chunk_size: int,
        callback: Callable[[np.ndarray, str], None]
    ):
        """
        Initialize audio input capture.
        Auto-detects the first Aggregate Device and uses its native settings.

        Args:
            chunk_size: Size of audio chunks
            callback: Function to call with audio data (data, source_id)
        """
        self.source_id = "audio"
        self.chunk_size = chunk_size
        self.callback = callback
        self._is_running = False
        self._is_paused = False
        self.stream: Optional[sd.InputStream] = None

        # Auto-detect aggregate device
        self.device_index, self.device_info = self._find_aggregate_device()
        self.sample_rate = int(self.device_info['default_samplerate'])
        self.channels = int(self.device_info['max_input_channels'])

        logger.info(f"Auto-detected audio device: {self.device_info['name']}")
        logger.info(f"Using sample rate: {self.sample_rate} Hz, channels: {self.channels}")

    def _find_aggregate_device(self) -> tuple[int, Any]:
        """
        Find the first Aggregate Device.

        Returns:
            Tuple of (device_index, device_info)
        """
        devices = sd.query_devices()

        # Look for aggregate device
        for i, dev in enumerate(devices):
            dev_name = str(dev['name']).lower()
            if 'aggregate' in dev_name and dev['max_input_channels'] > 0:
                logger.info(f"Found Aggregate Device at index {i}: {dev['name']}")
                return i, dev

        # Fallback: use default input device
        default_device = sd.query_devices(kind='input')
        default_index = sd.default.device[0] if isinstance(sd.default.device, tuple) else sd.default.device
        logger.warning("No Aggregate Device found, using default input device")
        return default_index, default_device

    def start(self) -> None:
        """Start capturing audio."""
        if self._is_running:
            logger.warning("Audio capture is already running")
            return

        try:
            logger.info(f"Starting audio capture on device {self.device_index}: {self.device_info['name']}")

            self.stream = sd.InputStream(
                device=self.device_index,
                channels=self.channels,
                samplerate=self.sample_rate,
                blocksize=self.chunk_size,
                callback=self._audio_callback
            )
            self.stream.start()
            self._is_running = True

            logger.info("Audio capture started successfully")

        except Exception as e:
            logger.error(f"Failed to start audio capture: {e}")
            logger.error(f"Device: {self.device_info['name']}, Index: {self.device_index}")
            logger.error(f"Channels: {self.channels}, Sample rate: {self.sample_rate}")
            raise

    def stop(self) -> None:
        """Stop capturing audio."""
        if not self._is_running:
            logger.warning("Audio capture is not running")
            return

        logger.info("Stopping audio capture")

        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None

        self._is_running = False
        logger.info("Audio capture stopped")

    def is_running(self) -> bool:
        """Check if capture is active."""
        return self._is_running

    def is_paused(self) -> bool:
        """Check if capture is paused."""
        return self._is_paused

    def toggle_pause(self) -> bool:
        """
        Toggle pause state of audio capture.

        Returns:
            True if now paused, False if now resumed
        """
        if not self._is_running:
            logger.warning("Cannot pause: audio capture is not running")
            return self._is_paused

        self._is_paused = not self._is_paused
        if self._is_paused:
            logger.info("Audio capture paused")
        else:
            logger.info("Audio capture resumed")
        return self._is_paused

    def _audio_callback(self, indata: np.ndarray, _frames: int, _time_info: Any, status: Any) -> None:
        """
        Callback function called by sounddevice when audio data is available.

        Args:
            indata: Input audio data
            frames: Number of frames
            time_info: Time information
            status: Status flags
        """
        # Skip processing if paused
        if self._is_paused:
            return

        if status:
            logger.warning(f"Audio callback status: {status}")

        # Convert to mono if needed (average all channels)
        if indata.shape[1] > 1:
            audio_data = np.mean(indata, axis=1)
        else:
            audio_data = indata[:, 0]

        # Call the callback with the audio data
        self.callback(audio_data.copy(), self.source_id)

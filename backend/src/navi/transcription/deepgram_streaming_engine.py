"""Streaming transcription engine using Deepgram v1 streaming API."""
import numpy as np
import threading
import queue
import time
from typing import Any, Callable, Dict, Optional
from deepgram import DeepgramClient
from deepgram.core.events import EventType
from ..utils.logger import get_logger

logger = get_logger(__name__)


def sink(_dict: Dict):
    logger.warning('No output_callback defined')
    return


class DeepgramStreamingEngine:
    """Handles real-time streaming transcription using Deepgram v1 streaming API."""

    def __init__(
        self,
        api_key: str,
        model: str = "flux-nova-2",
        language: Optional[str] = "en",
        output_callback: Callable[[Dict], None] = sink,
        sample_rate: int = 16000,
        encoding: str = "linear16"
    ):
        """
        Initialize Deepgram streaming transcription engine.

        Args:
            api_key: Deepgram API key
            model: Deepgram model (nova-2, nova-3, etc.)
            language: Language code
            output_callback: Function to call with transcription results
            sample_rate: Audio sample rate in Hz
            encoding: Audio encoding format
        """
        self.api_key = api_key
        self.model = model
        self.language = language
        self.output_callback = output_callback
        self.sample_rate = sample_rate
        self.encoding = encoding

        logger.info(f"Initializing Deepgram streaming client with model '{model}'...")
        # Initialize Deepgram client with API key
        self.client = DeepgramClient(api_key=api_key)
        logger.info("Deepgram streaming client initialized")

        # Connection
        self.connection: Optional[Any] = None
        self._is_running = False
        self._connection_lock = threading.Lock()

        # Queue for audio chunks
        self.audio_queue: queue.Queue[bytes] = queue.Queue()
        self.send_thread: Optional[threading.Thread] = None
        self.listen_thread: Optional[threading.Thread] = None

    def preload(self) -> None:
        return

    def start(self) -> None:
        """Start streaming transcription."""
        if self._is_running:
            logger.warning("Streaming engine is already running")
            return

        logger.info("Starting Deepgram v1 streaming connection...")
        self._is_running = True

        try:
            # Connect to Deepgram v1 streaming API
            with self._connection_lock:
                logger.info(f"Connecting with model={self.model}, encoding={self.encoding}, sample_rate={self.sample_rate}")

                connection_context = self.client.listen.v1.connect(
                    model=self.model,
                    language=self.language,
                    encoding=self.encoding,
                    sample_rate=str(self.sample_rate),  # Must be string
                    smart_format="true",  # Must be string
                    punctuate="true",  # Must be string
                    diarize="true",  # Must be string
                    interim_results="false"  # Must be string
                )

                # Enter context manager to get actual socket client
                self.connection = connection_context.__enter__()
                self.ctx = connection_context

                # Set up event handlers
                self.connection.on(EventType.OPEN, self._on_open)
                self.connection.on(EventType.MESSAGE, self._on_message)
                self.connection.on(EventType.CLOSE, self._on_close)
                self.connection.on(EventType.ERROR, self._on_error)

            logger.info("WebSocket connection established")

            # Start listening in a thread (it blocks!)
            self.listen_thread = threading.Thread(
                target=self.connection.start_listening,
                daemon=True
            )
            self.listen_thread.start()
            logger.info("Event listener started")

            # Start thread to send audio chunks
            self.send_thread = threading.Thread(target=self._send_audio_worker, daemon=True)
            self.send_thread.start()

            logger.info("Streaming transcription started")

        except Exception as e:
            logger.error(f"Failed to start streaming: {e}", exc_info=True)
            self._is_running = False
            raise

    def transcribe(self, audio: np.ndarray, source_id: str) -> None:
        """
        Stream audio chunk for transcription.

        Args:
            audio: Audio data chunk
            source_id: Source identifier (ignored in streaming mode)
        """
        if not self._is_running:
            logger.warning("Streaming engine is not running")
            return

        # Convert to bytes and queue for sending
        audio_bytes = self._numpy_to_bytes(audio)
        self.audio_queue.put(audio_bytes)

    def _send_audio_worker(self) -> None:
        """Worker thread that sends audio chunks to Deepgram."""
        logger.info("Audio send worker started")

        while self._is_running:
            # return
            try:
                # Get audio from queue with timeout
                audio_bytes = self.audio_queue.get(timeout=0.1)

                with self._connection_lock:
                    if self.connection:
                        # Send audio chunk to Deepgram (ListenV1MediaMessage is just bytes)
                        self.connection.send_media(audio_bytes)

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error sending audio: {e}")

        logger.info("Audio send worker stopped")

    def _on_open(self, _) -> None:
        """Handle connection open event."""
        logger.info("🟢 Deepgram connection opened")

    def _on_close(self, _) -> None:
        """Handle connection close event."""
        logger.info("🔴 Deepgram connection closed")

    def _on_error(self, error) -> None:
        """Handle connection error event."""
        logger.error(f"❌ Deepgram error: {error}")

    def _on_message(self, message) -> None:
        """
        Handle message from Deepgram.

        Args:
            message: Deepgram response message
        """
        try:
            # Check if it's bytes (shouldn't be for listen API)
            if isinstance(message, bytes):
                logger.debug("Received binary message (unexpected)")
                return

            # Get message type
            msg_type = getattr(message, "type", "Unknown")

            if msg_type == "Results":
                self._handle_transcription_result(message)
            elif msg_type == "Metadata":
                logger.debug(f"Received metadata: {message}")
            elif msg_type == "SpeechStarted":
                logger.debug("Speech started")
            elif msg_type == "UtteranceEnd":
                logger.debug("Utterance ended")
            else:
                logger.debug(f"Received {msg_type} event")

        except Exception as e:
            logger.error(f"Error handling message: {e}", exc_info=True)

    def _handle_transcription_result(self, message) -> None:
        """
        Handle a transcription result from Deepgram.

        Args:
            message: Deepgram Results message
        """
        try:
            # Extract transcript
            if not hasattr(message, 'channel') or not message.channel:
                return

            channel = message.channel
            if not hasattr(channel, 'alternatives') or not channel.alternatives:
                return

            alternative = channel.alternatives[0]
            text = alternative.transcript.strip()

            # Only send non-empty final transcripts
            is_final = message.is_final if hasattr(message, 'is_final') else True

            if not text:
                return

            # Extract speaker info if available
            speaker = None
            if hasattr(alternative, 'words') and alternative.words:
                # Get speaker from first word
                first_word = alternative.words[0]
                if hasattr(first_word, 'speaker'):
                    speaker = first_word.speaker

            # Build transcription result
            transcription_result = {
                'text': text,
                'source_id': 'audio',  # Single source in streaming mode
                'timestamp': time.time(),
                'is_final': is_final,
                'is_correction': False,
                'speaker': speaker
            }

            # Add segments/words if available
            if hasattr(alternative, 'words'):
                transcription_result['words'] = [
                    {
                        'word': w.word if hasattr(w, 'word') else str(w),
                        'start': w.start if hasattr(w, 'start') else 0,
                        'end': w.end if hasattr(w, 'end') else 0,
                        'speaker': w.speaker if hasattr(w, 'speaker') else None
                    }
                    for w in alternative.words
                ]

            # Send to output callback (only final results)
            if is_final:
                speaker_label = f" [Speaker {speaker}]" if speaker is not None else ""
                logger.debug(f"📝 Final transcript{speaker_label}: {text}")
                self.output_callback(transcription_result)
            else:
                logger.debug(f"Interim transcript: {text}")

        except Exception as e:
            logger.error(f"Error handling transcription result: {e}", exc_info=True)

    def _numpy_to_bytes(self, audio: np.ndarray) -> bytes:
        """
        Convert numpy array to audio bytes.

        Args:
            audio: Audio data as numpy array

        Returns:
            Audio as bytes (int16)
        """
        # Ensure audio is float32
        audio_float32 = audio.astype(np.float32) if audio.dtype != np.float32 else audio

        # Convert to int16 for streaming
        audio_int16 = (audio_float32 * 32767).astype(np.int16)

        return audio_int16.tobytes()

    def stop(self) -> None:
        """Stop streaming transcription."""
        if not self._is_running:
            return

        logger.info("Stopping Deepgram streaming...")
        self._is_running = False

        # Close connection
        with self._connection_lock:
            if self.connection:
                try:
                    # Send close control message
                    self.ctx.__exit__(None, None, None)
                    logger.info("Sent close message to Deepgram")
                except Exception as e:
                    logger.error(f"Error closing connection: {e}")
                finally:
                    self.connection = None

        # Wait for send thread
        if self.send_thread:
            self.send_thread.join(timeout=2.0)

        logger.info("Deepgram streaming stopped")

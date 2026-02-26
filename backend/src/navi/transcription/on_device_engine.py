"""On-device transcription engine using HuggingFace models."""
import numpy as np
import threading
import queue
import time
from typing import Callable, Dict, Optional
from ..utils.logger import get_logger
from ..system_prompts import GRANITE_SYSTEM_PROMPT, GRANITE_USER_PROMPT

logger = get_logger(__name__)


def sink(_dict: Dict):
    logger.warning('No output_callback defined')
    return


class OnDeviceTranscriptionEngine:
    """Handles on-device transcription using HuggingFace models."""

    def __init__(
        self,
        model_name: str = "openai/whisper-tiny",
        device: Optional[str] = None,
        output_callback: Callable[[Dict], None] = sink,
        sample_rate: int = 16000,
        chunk_length_s: float = 10.0,
        language: Optional[str] = "english"
    ):
        """
        Initialize on-device transcription engine.

        Args:
            model_name: HuggingFace model ID (e.g., 'nvidia/canary-1b', 'openai/whisper-tiny')
            device: Device to use ('cuda', 'cpu', or None for auto-detect)
            output_callback: Function to call with transcription results
            sample_rate: Audio sample rate in Hz
            chunk_length_s: Process audio in chunks of this duration (seconds)
            language: Language for transcription (e.g., 'english', 'spanish')
        """
        self.model_name = model_name
        self.output_callback = output_callback
        self.sample_rate = sample_rate
        self.chunk_length_s = chunk_length_s
        self.language = language

        # Audio buffering
        self.audio_buffer = []
        self.buffer_lock = threading.Lock()
        self.chunk_size = int(sample_rate * chunk_length_s)

        # Processing
        self._is_running = False
        self.process_thread: Optional[threading.Thread] = None
        self.audio_queue: queue.Queue[np.ndarray] = queue.Queue()

        # Model and pipeline (lazy loaded)
        self.pipe = None
        self.model = None
        self.processor = None
        self.is_custom_model = False
        self.device = device

        logger.info(f"Initialized OnDeviceTranscriptionEngine with model '{model_name}'")

    def preload(self) -> None:
        """
        Pre-load the model before starting transcription.
        Call this early to avoid delay when start() is called.
        """
        logger.info("Pre-loading transcription model...")
        self._load_model()
        logger.info("Model pre-loaded and ready")

    def _load_model(self):
        """Load the HuggingFace model and pipeline (lazy initialization)."""
        if self.pipe is not None or self.model is not None:
            return

        logger.info(f"Loading model '{self.model_name}'...")

        try:
            import torch
            from transformers import pipeline, AutoModelForSpeechSeq2Seq, AutoProcessor

            # Auto-detect device if not specified
            if self.device is None:
                if torch.cuda.is_available():
                    self.device = "cuda"
                    logger.info("CUDA detected - using GPU")
                elif torch.backends.mps.is_available():
                    self.device = "mps"
                    logger.info("MPS detected - using Apple Silicon GPU")
                else:
                    self.device = "cpu"
                    logger.info("Using CPU")

            # Determine torch dtype
            # Granite models need bfloat16, other models can use float16
            if 'granite' in self.model_name.lower():
                torch_dtype = torch.bfloat16
            else:
                torch_dtype = torch.float16 if self.device in ["cuda", "mps"] else torch.float32

            # Check if this is a known custom model that needs direct loading
            is_known_custom_model = any([
                'granite' in self.model_name.lower(),
                'canary' in self.model_name.lower(),
            ])

            # Try pipeline API first (works for standard models like Whisper)
            if not is_known_custom_model:
                try:
                    logger.info("Attempting to load with pipeline API...")
                    self.pipe = pipeline(
                        "automatic-speech-recognition",
                        model=self.model_name,
                        device=self.device,
                        torch_dtype=torch_dtype
                    )
                    self.is_custom_model = False
                    logger.info(f"Model loaded successfully with pipeline API on {self.device}")
                    return

                except (ValueError, OSError) as e:
                    logger.warning(f"Pipeline API failed: {e}")
                    logger.info("Attempting to load with custom model approach...")
            else:
                logger.info("Detected custom model (Granite/Canary), using direct loading...")

            # Fallback: Load model and processor directly (for Granite and similar models)
            logger.info("Loading model and processor directly...")
            self.processor = AutoProcessor.from_pretrained(self.model_name)
            self.model = AutoModelForSpeechSeq2Seq.from_pretrained(
                self.model_name,
                torch_dtype=torch_dtype,
                device_map=self.device
            )
            self.model.eval()
            self.is_custom_model = True
            logger.info(f"Custom model loaded successfully on {self.device}")

        except Exception as e:
            logger.error(f"Failed to load model: {e}", exc_info=True)
            raise

    def start(self) -> None:
        """Start transcription processing."""
        if self._is_running:
            logger.warning("Engine is already running")
            return

        logger.info("Starting on-device transcription engine...")

        # Load model
        self._load_model()

        self._is_running = True

        # Start processing thread
        self.process_thread = threading.Thread(target=self._process_audio_worker, daemon=True)
        self.process_thread.start()

        logger.info("On-device transcription started")

    def transcribe(self, audio: np.ndarray, source_id: str) -> None:
        """
        Queue audio chunk for transcription.

        Args:
            audio: Audio data chunk (float32, normalized to [-1, 1])
            source_id: Source identifier (ignored in single-source mode)
        """
        if not self._is_running:
            logger.warning("Engine is not running")
            return

        # Add to buffer
        with self.buffer_lock:
            self.audio_buffer.append(audio)

            # Check if we have enough audio to process
            total_samples = sum(len(chunk) for chunk in self.audio_buffer)

            if total_samples >= self.chunk_size:
                # Concatenate buffer
                audio_chunk = np.concatenate(self.audio_buffer)

                # Extract chunk for processing
                chunk_to_process = audio_chunk[:self.chunk_size]

                # Keep remainder in buffer
                remainder = audio_chunk[self.chunk_size:]
                self.audio_buffer = [remainder] if len(remainder) > 0 else []

                # Queue for processing
                self.audio_queue.put(chunk_to_process)

    def _process_audio_worker(self) -> None:
        """Worker thread that processes audio chunks."""
        logger.info("Audio processing worker started")

        while self._is_running:
            try:
                # Get audio chunk with timeout
                audio_chunk = self.audio_queue.get(timeout=0.5)

                # Ensure audio is float32 and normalized
                if audio_chunk.dtype != np.float32:
                    audio_chunk = audio_chunk.astype(np.float32)

                # Transcribe
                logger.debug(f"Processing audio chunk of {len(audio_chunk)} samples")
                start_time = time.time()

                # Use appropriate inference method
                if self.is_custom_model:
                    text = self._transcribe_custom_model(audio_chunk)
                else:
                    text = self._transcribe_pipeline(audio_chunk)

                elapsed = time.time() - start_time

                if text:
                    logger.debug(f"Transcribed in {elapsed:.2f}s: {text}")

                    # Build transcription result matching Deepgram format
                    transcription_result = {
                        'text': text,
                        'source_id': 'audio',
                        'timestamp': time.time(),
                        'is_final': True,
                        'is_correction': False,
                        'speaker': None,
                        'processing_time': elapsed
                    }

                    # Send to callback
                    self.output_callback(transcription_result)
                else:
                    logger.debug("Empty transcription result")

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error processing audio: {e}", exc_info=True)

        logger.info("Audio processing worker stopped")

    def _transcribe_pipeline(self, audio_chunk: np.ndarray) -> str:
        """Transcribe audio using pipeline API (standard models like Whisper)."""
        try:
            # Prepare generation kwargs
            generate_kwargs = {}
            if self.language and self.language != "auto":
                if 'whisper' in self.model_name.lower():
                    generate_kwargs["language"] = self.language

            # Run pipeline
            if self.pipe is None:
                return ""

            result = self.pipe(
                audio_chunk,
                chunk_length_s=self.chunk_length_s,
                generate_kwargs=generate_kwargs
            )

            # Extract text
            return result.get('text', '').strip() if isinstance(result, dict) else str(result).strip()

        except Exception as e:
            logger.error(f"Pipeline transcription error: {e}", exc_info=True)
            return ""

    def _transcribe_custom_model(self, audio_chunk: np.ndarray) -> str:
        """Transcribe audio using custom model (Granite and similar)."""
        try:
            import torch

            if self.model is None or self.processor is None:
                return ""

            # Convert numpy audio to torch tensor
            audio_tensor = torch.from_numpy(audio_chunk).float()

            # Granite models require 16kHz mono audio
            if 'granite' in self.model_name.lower():
                import torchaudio.transforms as T

                # Resample to 16kHz if needed
                if self.sample_rate != 16000:
                    resampler = T.Resample(orig_freq=self.sample_rate, new_freq=16000)
                    audio_tensor = resampler(audio_tensor)

                # Add batch dimension for mono audio
                audio_tensor = audio_tensor.unsqueeze(0)

            # Granite models use a chat-based interface
            if 'granite' in self.model_name.lower():
                # Create chat prompt for Granite
                chat = [
                    {"role": "system", "content": GRANITE_SYSTEM_PROMPT},
                    {"role": "user", "content": GRANITE_USER_PROMPT},
                ]

                # Format prompt using tokenizer's chat template
                tokenizer = self.processor.tokenizer
                prompt = tokenizer.apply_chat_template(
                    chat,
                    tokenize=False,
                    add_generation_prompt=True
                )

                # Process with prompt and audio (no sampling_rate parameter)
                inputs = self.processor(
                    prompt,
                    audio_tensor,
                    device=self.device,
                    return_tensors="pt"
                )

                # Explicitly move all inputs to device (MPS workaround)
                inputs = {k: v.to(self.device) if isinstance(v, torch.Tensor) else v
                         for k, v in inputs.items()}
            else:
                # Generic approach for other models
                # Add batch dimension if not present
                if audio_tensor.dim() == 1:
                    audio_tensor = audio_tensor.unsqueeze(0)

                inputs = self.processor(
                    audio_tensor,
                    sampling_rate=self.sample_rate,
                    return_tensors="pt"
                )
                # Move to device
                inputs = {k: v.to(self.device) for k, v in inputs.items()}

            # Generate transcription
            with torch.no_grad():
                generated_ids = self.model.generate(**inputs, max_new_tokens=256)

            # Decode transcription
            transcription = self.processor.batch_decode(
                generated_ids,
                skip_special_tokens=True
            )

            result = transcription[0].strip() if transcription else ""

            # For Granite, extract only the assistant's response
            if 'granite' in self.model_name.lower():
                # Look for the assistant marker and extract what comes after
                if 'assistant' in result:
                    # Split on 'assistant' and take the last part
                    parts = result.split('assistant')
                    result = parts[-1].strip()

            return result

        except Exception as e:
            logger.error(f"Custom model transcription error: {e}", exc_info=True)
            return ""

    def stop(self) -> None:
        """Stop transcription processing."""
        if not self._is_running:
            return

        logger.info("Stopping on-device transcription...")
        self._is_running = False

        # Process any remaining audio in buffer
        with self.buffer_lock:
            if self.audio_buffer:
                total_samples = sum(len(chunk) for chunk in self.audio_buffer)
                if total_samples > self.sample_rate * 0.5:  # At least 0.5s of audio
                    audio_chunk = np.concatenate(self.audio_buffer)
                    self.audio_queue.put(audio_chunk)
                self.audio_buffer = []

        # Wait for processing thread
        if self.process_thread:
            self.process_thread.join(timeout=5.0)

        logger.info("On-device transcription stopped")

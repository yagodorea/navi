"""Factory for creating transcription engines."""
from typing import Callable, Dict, Union
from ..config import TranscriptionConfig
from .deepgram_streaming_engine import DeepgramStreamingEngine
from .on_device_engine import OnDeviceTranscriptionEngine
from ..utils.logger import get_logger

logger = get_logger(__name__)


def create_transcription_engine(
    config: TranscriptionConfig,
    output_callback: Callable[[Dict], None]
) -> Union[DeepgramStreamingEngine, OnDeviceTranscriptionEngine]:
    """
    Create a transcription engine based on configuration.

    Args:
        config: Transcription configuration
        output_callback: Function to call with transcription results

    Returns:
        Transcription engine instance (DeepgramStreamingEngine or OnDeviceTranscriptionEngine)

    Raises:
        ValueError: If required settings are not provided or engine type is invalid
    """
    engine_type = config.engine if hasattr(config, 'engine') else "deepgram"

    if engine_type == "deepgram":
        return _create_deepgram_engine(config, output_callback)
    elif engine_type == "on_device":
        return _create_on_device_engine(config, output_callback)
    else:
        raise ValueError(f"Invalid engine type: {engine_type}. Must be 'deepgram' or 'on_device'")


def _create_deepgram_engine(
    config: TranscriptionConfig,
    output_callback: Callable[[Dict], None]
) -> DeepgramStreamingEngine:
    """Create Deepgram streaming transcription engine."""
    # Validate required Deepgram settings
    if not hasattr(config, 'deepgram_api_key') or not config.deepgram_api_key:
        raise ValueError(
            "Deepgram API key is required. Set 'deepgram_api_key' in config or "
            "DEEPGRAM_API_KEY environment variable."
        )

    model = config.deepgram_model if hasattr(config, 'deepgram_model') else "nova-2"

    logger.info(f"Creating Deepgram streaming transcription engine with model '{model}'")

    return DeepgramStreamingEngine(
        api_key=config.deepgram_api_key,
        model=model,
        language=config.language,
        output_callback=output_callback,
        sample_rate=config.sample_rate
    )


def _create_on_device_engine(
    config: TranscriptionConfig,
    output_callback: Callable[[Dict], None]
) -> OnDeviceTranscriptionEngine:
    """Create on-device transcription engine."""
    model_name = config.on_device_model if hasattr(config, 'on_device_model') else "openai/whisper-tiny"
    device = config.on_device_device if hasattr(config, 'on_device_device') else None
    chunk_length_s = config.on_device_chunk_length_s if hasattr(config, 'on_device_chunk_length_s') else 10.0

    logger.info(f"Creating on-device transcription engine with model '{model_name}'")

    return OnDeviceTranscriptionEngine(
        model_name=model_name,
        device=device,
        output_callback=output_callback,
        sample_rate=config.sample_rate,
        chunk_length_s=chunk_length_s,
        language=config.language
    )

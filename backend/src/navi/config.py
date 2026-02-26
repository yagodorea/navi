"""Configuration management for Navi."""
import json
import os
from pathlib import Path
from typing import Optional
import yaml
from pydantic import BaseModel, Field
from dotenv import load_dotenv


class AudioDeviceConfig(BaseModel):
    """Configuration for an audio device."""
    device_index: int = 0
    auto_detect: bool = False
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024


class AudioConfig(BaseModel):
    """Audio capture configuration."""
    device: AudioDeviceConfig  # Single aggregate device (microphone + system audio)


class TranscriptionConfig(BaseModel):
    """Transcription configuration."""
    # Engine selection
    engine: str = "deepgram"  # "deepgram" or "on_device"

    # Deepgram settings (when engine="deepgram")
    deepgram_api_key: Optional[str] = None
    deepgram_model: str = "nova-2"  # nova-2, nova-3, etc.

    # On-device settings (when engine="on_device")
    on_device_model: str = "openai/whisper-tiny"  # HuggingFace model ID
    on_device_device: Optional[str] = None  # "cuda", "mps", "cpu", or None for auto
    on_device_chunk_length_s: float = 10.0  # Process audio in chunks of this duration

    # Common settings
    language: Optional[str] = "en"
    sample_rate: int = 16000


class ConsoleOutputConfig(BaseModel):
    """Console output configuration."""
    enabled: bool = True
    show_timestamps: bool = True
    color_by_source: bool = False  # Single source mode
    audio_color: str = "cyan"


class TextFileOutputConfig(BaseModel):
    """Text file output configuration."""
    enabled: bool = True
    path: str = "output/transcripts/transcript_{timestamp}.txt"
    append_mode: bool = True


class StructuredLogOutputConfig(BaseModel):
    """Structured log output configuration."""
    enabled: bool = True
    path: str = "output/logs/transcript_{timestamp}.jsonl"
    format: str = "jsonl"


class AdvancedAnalysisConfig(BaseModel):
    """Configuration for advanced multi-agent analysis mode."""
    # Per-agent enable flags
    topic_analyzer: bool = True
    signal_detector: bool = True
    inconsistency_detector: bool = True
    question_suggester: bool = True

    # Per-agent cadences (seconds)
    topic_analyzer_cadence_seconds: float = 120.0  # 2 minutes
    signal_detector_cadence_seconds: float = 20.0
    inconsistency_detector_cadence_seconds: float = 20.0
    question_suggester_cadence_seconds: float = 60.0  # 1 minute

    # Per-agent context sizes (number of utterances to send)
    topic_analyzer_context_size: int = 15
    signal_detector_context_size: int = 10
    inconsistency_detector_context_size: int = 20
    question_suggester_context_size: int = 15

    # Parallel execution settings
    max_concurrent_agents: int = 4


class LLMAnalysisConfig(BaseModel):
    """LLM analysis configuration."""
    enabled: bool = False
    provider: str = "gemini"  # "gemini", "openai"
    mode: str = "standard"  # "standard" or "advanced"

    # Gemini settings
    gemini_api_key: Optional[str] = None
    gemini_model: str = "gemini-1.5-flash-latest"

    # Advanced mode settings
    advanced: AdvancedAnalysisConfig = AdvancedAnalysisConfig()

    # Allowed models for per-session configuration
    allowed_models: list[str] = [
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-2.5-pro",
        "gemini-1.5-flash-latest",
        "gemini-1.5-flash",
        "gemini-1.5-pro-latest",
        "gemini-1.5-pro",
        "gemini-2.0-flash-exp",
    ]

    # Per-session config validation limits
    min_analysis_cadence_seconds: float = 10.0  # Minimum seconds between analyses
    max_system_prompt_length: int = 10000  # Max characters for custom system prompt

    # OpenAI settings (fallback)
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o-mini"

    # Initial context (pre-interview)
    require_initial_context: bool = True  # If true, will prompt user to select context file before interview

    # Triggering strategy (simplified - let LLM decide when to respond)
    min_utterances_before_analysis: int = 4  # Minimum utterances before first analysis
    utterances_between_analysis: int = 6     # Trigger after 6 new utterances
    max_seconds_between_analysis: float = 20.0  # OR trigger after 20 seconds (whichever comes first)

    # Context management
    max_context_utterances: int = 20  # Sliding window size
    context_utterances_to_send: int = 10  # How many to include in API call

    # Performance
    max_concurrent_requests: int = 2
    min_seconds_between_requests: float = 3.0
    request_timeout_seconds: float = 10.0

    # Output
    show_in_console: bool = True
    console_color: str = "magenta"
    save_to_file: bool = True
    analysis_log_path: str = "output/analysis/analysis_{timestamp}.jsonl"


class OutputConfig(BaseModel):
    """Output configuration."""
    console: ConsoleOutputConfig
    text_file: TextFileOutputConfig
    structured_log: StructuredLogOutputConfig


class AppConfig(BaseModel):
    """Application configuration."""
    log_level: str = "INFO"
    log_file_path: Optional[str] = "output/logs/app_{timestamp}.jsonl"
    graceful_shutdown_timeout: float = 5.0


class SupabaseConfig(BaseModel):
    """Supabase configuration for service mode."""
    enabled: bool = True
    url: str = "http://localhost:54321"
    key: str = ""  # Supabase anon key
    service_role_key: Optional[str] = None  # For admin operations


class APIKeyConfig(BaseModel):
    """Single API key configuration."""
    key: str
    name: str
    rate_limit: int = 100  # requests per minute


class AuthConfig(BaseModel):
    """Authentication configuration for service mode."""
    enabled: bool = False
    api_keys: list[APIKeyConfig] = []
    jwt_secret: Optional[str] = None
    jwt_expiry_hours: int = 24


class ServiceConfig(BaseModel):
    """Service mode configuration."""
    host: str = "0.0.0.0"
    port: int = 8000
    max_sessions: int = 10
    session_timeout_seconds: float = 3600.0
    supabase: SupabaseConfig = SupabaseConfig()
    auth: AuthConfig = AuthConfig()


class Config(BaseModel):
    """Main configuration class."""
    audio: AudioConfig
    transcription: TranscriptionConfig
    output: OutputConfig
    analysis: LLMAnalysisConfig = LLMAnalysisConfig()
    app: AppConfig
    service: ServiceConfig = ServiceConfig()

    @classmethod
    def load(cls, config_path: Optional[str] = None) -> "Config":
        """
        Load configuration from YAML file and environment variables.

        Args:
            config_path: Path to YAML config file. If None, uses default.

        Returns:
            Loaded and validated configuration.
        """
        # Determine backend root (3 levels up from this file: backend/src/navi/config.py)
        backend_root = Path(__file__).parent.parent.parent
        # Monorepo root is one level above backend
        monorepo_root = backend_root.parent

        # Load environment variables from .env file in monorepo root
        env_file = monorepo_root / ".env"
        load_dotenv(dotenv_path=env_file)

        # Determine config file path
        if config_path is None:
            # Use default config from backend directory
            config_file = backend_root / "config" / "default_config.yaml"
        else:
            config_file = Path(config_path)

        # Load YAML config
        if config_file.exists():
            with open(config_file, 'r') as f:
                config_dict = yaml.safe_load(f)
        else:
            config_dict = {}

        # Override with environment variables
        config_dict = cls._apply_env_overrides(config_dict)

        # Create and validate config
        return cls(**config_dict)

    @staticmethod
    def _apply_env_overrides(config_dict: dict) -> dict:
        """Apply environment variable overrides to config dict."""
        # Transcription engine selection
        if os.getenv("TRANSCRIPTION_ENGINE"):
            config_dict.setdefault("transcription", {})
            config_dict["transcription"]["engine"] = os.getenv("TRANSCRIPTION_ENGINE")

        # Deepgram configuration
        if os.getenv("DEEPGRAM_API_KEY"):
            config_dict.setdefault("transcription", {})
            config_dict["transcription"]["deepgram_api_key"] = os.getenv("DEEPGRAM_API_KEY")

        if os.getenv("DEEPGRAM_MODEL"):
            config_dict.setdefault("transcription", {})
            config_dict["transcription"]["deepgram_model"] = os.getenv("DEEPGRAM_MODEL")

        # On-device configuration
        if os.getenv("ON_DEVICE_MODEL"):
            config_dict.setdefault("transcription", {})
            config_dict["transcription"]["on_device_model"] = os.getenv("ON_DEVICE_MODEL")

        if os.getenv("ON_DEVICE_DEVICE"):
            config_dict.setdefault("transcription", {})
            config_dict["transcription"]["on_device_device"] = os.getenv("ON_DEVICE_DEVICE")

        # LLM Analysis configuration
        if os.getenv("GEMINI_API_KEY"):
            config_dict.setdefault("analysis", {})
            config_dict["analysis"]["gemini_api_key"] = os.getenv("GEMINI_API_KEY")

        if os.getenv("OPENAI_API_KEY"):
            config_dict.setdefault("analysis", {})
            config_dict["analysis"]["openai_api_key"] = os.getenv("OPENAI_API_KEY")

        # Audio device index
        device_index = os.getenv("AUDIO_DEVICE_INDEX")
        if device_index:
            config_dict.setdefault("audio", {}).setdefault("device", {})
            config_dict["audio"]["device"]["device_index"] = int(device_index)

        # Output paths
        if os.getenv("TRANSCRIPT_OUTPUT_DIR"):
            config_dict.setdefault("output", {}).setdefault("text_file", {})
            transcript_dir = os.getenv("TRANSCRIPT_OUTPUT_DIR")
            config_dict["output"]["text_file"]["path"] = f"{transcript_dir}/transcript_{{timestamp}}.txt"

        if os.getenv("LOG_OUTPUT_DIR"):
            config_dict.setdefault("output", {}).setdefault("structured_log", {})
            log_dir = os.getenv("LOG_OUTPUT_DIR")
            config_dict["output"]["structured_log"]["path"] = f"{log_dir}/transcript_{{timestamp}}.jsonl"

        # App configuration
        if os.getenv("LOG_LEVEL"):
            config_dict.setdefault("app", {})
            config_dict["app"]["log_level"] = os.getenv("LOG_LEVEL")

        # Service mode Supabase configuration
        if os.getenv("SUPABASE_URL"):
            config_dict.setdefault("service", {}).setdefault("supabase", {})
            config_dict["service"]["supabase"]["url"] = os.getenv("SUPABASE_URL")

        if os.getenv("SUPABASE_KEY"):
            config_dict.setdefault("service", {}).setdefault("supabase", {})
            config_dict["service"]["supabase"]["key"] = os.getenv("SUPABASE_KEY")

        if os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
            config_dict.setdefault("service", {}).setdefault("supabase", {})
            config_dict["service"]["supabase"]["service_role_key"] = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

        supabase_enabled = os.getenv("SUPABASE_ENABLED")
        if supabase_enabled is not None:
            config_dict.setdefault("service", {}).setdefault("supabase", {})
            config_dict["service"]["supabase"]["enabled"] = supabase_enabled.lower() in ("true", "1", "yes")

        # Service mode auth configuration
        auth_enabled = os.getenv("AUTH_ENABLED")
        if auth_enabled:
            config_dict.setdefault("service", {}).setdefault("auth", {})
            config_dict["service"]["auth"]["enabled"] = auth_enabled.lower() in ("true", "1", "yes")

        # AUTH_API_KEYS can be a JSON string of API keys for simple deployment
        # Format: [{"key": "sk-xxx", "name": "client1", "rate_limit": 100}, ...]
        auth_api_keys = os.getenv("AUTH_API_KEYS")
        if auth_api_keys:
            config_dict.setdefault("service", {}).setdefault("auth", {})
            try:
                config_dict["service"]["auth"]["api_keys"] = json.loads(auth_api_keys)
            except json.JSONDecodeError:
                pass  # Ignore invalid JSON, fall back to config file

        # JWT configuration
        if os.getenv("JWT_SECRET"):
            config_dict.setdefault("service", {}).setdefault("auth", {})
            config_dict["service"]["auth"]["jwt_secret"] = os.getenv("JWT_SECRET")

        jwt_expiry = os.getenv("JWT_EXPIRY_HOURS")
        if jwt_expiry:
            config_dict.setdefault("service", {}).setdefault("auth", {})
            config_dict["service"]["auth"]["jwt_expiry_hours"] = int(jwt_expiry)

        return config_dict

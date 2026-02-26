"""Session management for service mode."""

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any, Callable, TYPE_CHECKING

from ..config import Config, LLMAnalysisConfig
from ..transcription.engine_factory import create_transcription_engine
from ..analysis.llm_analyzer import LLMAnalyzer
from ..analysis.conversation_context import ConversationContext
from ..utils.logger import get_logger

if TYPE_CHECKING:
    from .repositories import Database, SessionRepository

logger = get_logger(__name__)


@dataclass
class SessionAnalysisConfig:
    """Per-session analysis configuration overrides.

    All fields are optional - when None, the server default is used.
    """

    analysis_enabled: Optional[bool] = None
    analysis_mode: Optional[str] = None  # "standard" or "advanced"
    analysis_model: Optional[str] = None
    analysis_cadence: Optional[float] = None  # seconds between analyses
    utterances_between_analysis: Optional[int] = None
    context_utterances_to_send: Optional[int] = None
    system_prompt: Optional[str] = None
    transcription_model: Optional[str] = None

    # Advanced mode per-agent settings
    topic_analyzer_enabled: Optional[bool] = None
    signal_detector_enabled: Optional[bool] = None
    inconsistency_detector_enabled: Optional[bool] = None
    question_suggester_enabled: Optional[bool] = None

    def apply_to_config(self, base_config: LLMAnalysisConfig) -> LLMAnalysisConfig:
        """Apply overrides to a base config, returning a new config.

        Args:
            base_config: The server's default LLMAnalysisConfig

        Returns:
            A new LLMAnalysisConfig with overrides applied
        """
        # Create a dict from the base config
        config_dict = base_config.model_dump()

        # Apply overrides
        if self.analysis_enabled is not None:
            config_dict["enabled"] = self.analysis_enabled
        if self.analysis_mode is not None:
            config_dict["mode"] = self.analysis_mode
        if self.analysis_model is not None:
            config_dict["gemini_model"] = self.analysis_model
        if self.analysis_cadence is not None:
            config_dict["max_seconds_between_analysis"] = self.analysis_cadence
        if self.utterances_between_analysis is not None:
            config_dict["utterances_between_analysis"] = (
                self.utterances_between_analysis
            )
        if self.context_utterances_to_send is not None:
            config_dict["context_utterances_to_send"] = self.context_utterances_to_send

        # Apply advanced mode agent overrides
        if any(
            [
                self.topic_analyzer_enabled is not None,
                self.signal_detector_enabled is not None,
                self.inconsistency_detector_enabled is not None,
                self.question_suggester_enabled is not None,
            ]
        ):
            advanced_dict = config_dict.get("advanced", {})
            if self.topic_analyzer_enabled is not None:
                advanced_dict["topic_analyzer"] = self.topic_analyzer_enabled
            if self.signal_detector_enabled is not None:
                advanced_dict["signal_detector"] = self.signal_detector_enabled
            if self.inconsistency_detector_enabled is not None:
                advanced_dict["inconsistency_detector"] = (
                    self.inconsistency_detector_enabled
                )
            if self.question_suggester_enabled is not None:
                advanced_dict["question_suggester"] = self.question_suggester_enabled
            config_dict["advanced"] = advanced_dict

        return LLMAnalysisConfig(**config_dict)


class SessionStatus(str, Enum):
    """Session lifecycle states."""

    CREATED = "created"
    CONTEXT_ANALYZED = "context_analyzed"
    ACTIVE = "active"
    COMPLETED = "completed"


@dataclass
class Session:
    """Represents an active interview session."""

    session_id: str
    created_at: float
    status: SessionStatus
    config: Config
    sample_rate: int = 16000
    transcription_engine: Optional[Any] = None
    llm_analyzer: Optional[LLMAnalyzer] = None
    conversation_context: Optional[ConversationContext] = None
    initial_analysis: Optional[Dict] = None
    websocket: Optional[Any] = None
    session_analysis_config: Optional[SessionAnalysisConfig] = None
    _send_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    _loop: Optional[asyncio.AbstractEventLoop] = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Set the event loop for async operations."""
        self._loop = loop

    def queue_message(self, message: Dict) -> None:
        """Queue a message to be sent via WebSocket (thread-safe)."""
        if self._loop and self.websocket:
            self._loop.call_soon_threadsafe(self._send_queue.put_nowait, message)

    async def get_next_message(self) -> Dict:
        """Get the next message from the queue."""
        return await self._send_queue.get()

    def start_transcription(self, output_callback: Callable[[Dict], None]) -> None:
        """Initialize and start the transcription engine."""
        # Update sample rate in config
        self.config.transcription.sample_rate = self.sample_rate

        self.transcription_engine = create_transcription_engine(
            config=self.config.transcription, output_callback=output_callback
        )
        self.transcription_engine.start()
        self.status = SessionStatus.ACTIVE
        logger.info(f"Session {self.session_id}: transcription started")

    def stop_transcription(self) -> None:
        """Stop the transcription engine."""
        if self.transcription_engine:
            self.transcription_engine.stop()
            self.transcription_engine = None
            logger.info(f"Session {self.session_id}: transcription stopped")

    def get_summary(self) -> Dict:
        """Get final session summary."""
        summary = {
            "session_id": self.session_id,
            "topics": [],
            "positive_signals": [],
            "negative_signals": [],
            "inconsistencies": [],
            "total_utterances": 0,
        }

        if self.llm_analyzer:
            llm_summary = self.llm_analyzer.get_final_summary()
            summary.update(
                {
                    "topics": llm_summary.get("topics", []),
                    "positive_signals": llm_summary.get("positive_signals", []),
                    "negative_signals": llm_summary.get("negative_signals", []),
                    "inconsistencies": llm_summary.get("inconsistencies", []),
                    "total_utterances": llm_summary.get("total_utterances", 0),
                }
            )

        return summary

    def cleanup(self) -> None:
        """Clean up session resources."""
        self.stop_transcription()
        if self.llm_analyzer:
            self.llm_analyzer.stop()
            self.llm_analyzer = None
        self.status = SessionStatus.COMPLETED
        logger.info(f"Session {self.session_id}: cleaned up")


class SessionManager:
    """Manages active sessions with optional Supabase persistence."""

    def __init__(
        self,
        config: Config,
        database: Optional["Database"] = None,
        session_repo: Optional["SessionRepository"] = None,
    ):
        """
        Initialize session manager.

        Args:
            config: Application configuration
            database: Optional Supabase database instance for persistence
            session_repo: Optional SessionRepository for session persistence
        """
        self.config = config
        self.sessions: Dict[str, Session] = {}
        self.database = database
        self.session_repo = session_repo
        self._lock = asyncio.Lock()

    async def create_session(
        self,
        initial_context: Optional[str] = None,
        sample_rate: int = 16000,
        session_analysis_config: Optional[SessionAnalysisConfig] = None,
    ) -> Session:
        """
        Create a new session.

        Args:
            initial_context: Optional initial context for pre-interview analysis
            sample_rate: Audio sample rate in Hz
            session_analysis_config: Optional per-session analysis config overrides

        Returns:
            Created Session object
        """
        async with self._lock:
            # Check session limit
            if len(self.sessions) >= self.config.service.max_sessions:
                raise RuntimeError(
                    f"Maximum sessions ({self.config.service.max_sessions}) reached"
                )

            session_id = str(uuid.uuid4())
            session = Session(
                session_id=session_id,
                created_at=time.time(),
                status=SessionStatus.CREATED,
                config=self.config,
                sample_rate=sample_rate,
                session_analysis_config=session_analysis_config,
            )

            # Compute effective analysis config (apply per-session overrides)
            effective_analysis_config = self.config.analysis
            if session_analysis_config:
                effective_analysis_config = session_analysis_config.apply_to_config(
                    self.config.analysis
                )

            # Initialize LLM analyzer if enabled
            if effective_analysis_config.enabled:

                def analysis_callback(analysis: Dict) -> None:
                    # Check if this is a system message (pass through directly)
                    if analysis.get("type") == "system_message":
                        session.queue_message(analysis)
                        return

                    # Check if this is an advanced mode analysis (already formatted)
                    if analysis.get("mode") == "advanced":
                        session.queue_message(analysis)
                        # Persist analysis to database
                        if (
                            self.session_repo
                            and self.session_repo.enabled
                            and session._loop
                        ):
                            session._loop.create_task(
                                self.session_repo.save_analysis(session_id, analysis)
                            )
                        return

                    # Standard mode analysis message
                    session.queue_message(
                        {
                            "type": "analysis",
                            "current_theme": analysis.get("current_theme", ""),
                            "topics": analysis.get("topics", []),
                            "signals": analysis.get("signals", {}),
                            "suggested_questions": analysis.get(
                                "suggested_questions", []
                            ),
                        }
                    )
                    # Persist analysis to database
                    if (
                        self.session_repo
                        and self.session_repo.enabled
                        and session._loop
                    ):
                        session._loop.create_task(
                            self.session_repo.save_analysis(session_id, analysis)
                        )

                # Get custom system prompt if provided
                custom_system_prompt = (
                    session_analysis_config.system_prompt
                    if session_analysis_config
                    else None
                )

                session.llm_analyzer = LLMAnalyzer(
                    config=effective_analysis_config,
                    analysis_callback=analysis_callback,
                    custom_system_prompt=custom_system_prompt,
                    initial_context=initial_context,  # Pass for advanced mode agents
                )

                # Run initial context analysis if provided
                if initial_context:
                    initial_analysis = session.llm_analyzer.analyze_initial_context(
                        initial_context
                    )
                    session.initial_analysis = initial_analysis
                    session.status = SessionStatus.CONTEXT_ANALYZED

            self.sessions[session_id] = session

            # Persist to database
            if self.session_repo and self.session_repo.enabled:
                await self.session_repo.create(
                    session_id=session_id,
                    sample_rate=sample_rate,
                    initial_analysis=session.initial_analysis,
                )

            # Build log message with config details
            config_details = []
            if session_analysis_config:
                if session_analysis_config.analysis_mode:
                    config_details.append(
                        f"mode={session_analysis_config.analysis_mode}"
                    )
                if session_analysis_config.analysis_model:
                    config_details.append(
                        f"model={session_analysis_config.analysis_model}"
                    )
                if session_analysis_config.analysis_cadence:
                    config_details.append(
                        f"cadence={session_analysis_config.analysis_cadence}s"
                    )
                if session_analysis_config.utterances_between_analysis:
                    config_details.append(
                        f"utterances={session_analysis_config.utterances_between_analysis}"
                    )
                if session_analysis_config.context_utterances_to_send:
                    config_details.append(
                        f"context_size={session_analysis_config.context_utterances_to_send}"
                    )
                if session_analysis_config.system_prompt:
                    config_details.append("custom_prompt=yes")
            config_str = ", ".join(config_details) if config_details else "defaults"

            logger.info(
                f"Session started: {session_id} | "
                f"sample_rate={sample_rate}Hz | "
                f"context={'yes' if initial_context else 'no'} | "
                f"llm_analysis={'enabled' if effective_analysis_config.enabled else 'disabled'} | "
                f"mode={effective_analysis_config.mode} | "
                f"config=[{config_str}]"
            )
            return session

    async def get_session(self, session_id: str) -> Optional[Session]:
        """Get a session by ID."""
        return self.sessions.get(session_id)

    async def complete_session(self, session_id: str) -> Optional[Dict]:
        """
        Complete a session, generate summary, and clean up resources.

        Returns:
            Session summary or None if not found
        """
        async with self._lock:
            session = self.sessions.pop(session_id, None)
            if session:
                duration_seconds = time.time() - session.created_at
                duration_minutes = duration_seconds / 60
                summary = session.get_summary()
                session.cleanup()

                # Persist final summary to database
                if self.session_repo and self.session_repo.enabled:
                    await self.session_repo.complete(session_id, summary)

                logger.info(
                    f"Session completed: {session_id} | "
                    f"duration={duration_minutes:.1f}min | "
                    f"utterances={summary.get('total_utterances', 0)} | "
                    f"topics={len(summary.get('topics', []))}"
                )
                return summary
            return None

    async def save_transcription(
        self, session_id: str, transcription: Dict, speaker_label: str = "Unknown"
    ) -> None:
        """
        Save a transcription to the database.

        Args:
            session_id: Session identifier
            transcription: Transcription data
            speaker_label: Human-readable speaker label (e.g., "Interviewer", "Candidate")
        """
        if self.session_repo and self.session_repo.enabled:
            await self.session_repo.save_transcription(
                session_id, transcription, speaker_label
            )

    async def get_session_data(self, session_id: str) -> Optional[Dict]:
        """
        Get full session data from database.

        Args:
            session_id: Session identifier

        Returns:
            Full session data or None
        """
        if self.session_repo and self.session_repo.enabled:
            return await self.session_repo.get_full(session_id)
        return None

    async def list_sessions(
        self, status: Optional[str] = None, limit: int = 100, skip: int = 0
    ) -> List[Dict]:
        """
        List sessions from database.

        Args:
            status: Filter by status
            limit: Maximum sessions to return
            skip: Sessions to skip

        Returns:
            List of session metadata
        """
        if self.session_repo and self.session_repo.enabled:
            return await self.session_repo.list(status, limit, skip)
        return []

    def get_active_count(self) -> int:
        """Get number of active sessions."""
        return len(self.sessions)

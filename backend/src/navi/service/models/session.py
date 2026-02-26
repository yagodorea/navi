"""Pydantic models for session API."""

from enum import Enum
from typing import List, Optional, Dict, Any

from pydantic import BaseModel, Field


class AudioFormat(str, Enum):
    """Supported audio formats."""
    PCM_INT16 = "pcm_int16"


class CreateSessionRequest(BaseModel):
    """Request to create a new session."""
    initial_context: Optional[str] = Field(
        None,
        description="Initial interview context (company, role, candidate info)"
    )
    audio_sample_rate: int = Field(
        16000,
        description="Audio sample rate in Hz"
    )
    audio_format: AudioFormat = Field(
        AudioFormat.PCM_INT16,
        description="Audio format for WebSocket streaming"
    )


class CreateSessionResponse(BaseModel):
    """Response after creating a session."""
    session_id: str
    websocket_url: str
    initial_analysis: Optional[Dict[str, Any]] = None


class TranscriptionMessage(BaseModel):
    """Transcription result message sent via WebSocket."""
    type: str = "transcription"
    text: str
    speaker: int = 0
    timestamp: float
    is_final: bool = True


class AnalysisMessage(BaseModel):
    """Analysis result message sent via WebSocket (standard mode)."""
    type: str = "analysis"
    current_theme: str = ""
    topics: List[str] = []
    signals: Dict[str, List[str]] = {}
    suggested_questions: List[str] = []


class TopicAnalysis(BaseModel):
    """Topic analysis from advanced mode."""
    current_theme: str = ""
    topics: List[str] = []


class AdvancedAnalysisMessage(BaseModel):
    """Analysis result message sent via WebSocket (advanced mode)."""
    type: str = "analysis"
    mode: str = "advanced"
    timestamp: float
    topic_analysis: Optional[TopicAnalysis] = None
    signals: Optional[Dict[str, List[str]]] = None
    inconsistencies: Optional[List[str]] = None
    suggested_questions: Optional[List[str]] = None
    triggered_by: Optional[str] = None  # "analyze_now" if manually triggered


class ErrorMessage(BaseModel):
    """Error message sent via WebSocket."""
    type: str = "error"
    error: str
    code: str = "UNKNOWN_ERROR"


class SessionSummaryResponse(BaseModel):
    """Final session summary returned when session ends."""
    session_id: str
    topics: List[str] = []
    positive_signals: List[str] = []
    negative_signals: List[str] = []
    inconsistencies: List[str] = []
    total_utterances: int = 0


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "healthy"
    active_sessions: int = 0

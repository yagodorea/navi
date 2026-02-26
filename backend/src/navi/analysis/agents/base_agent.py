"""Base agent class for multi-agent analysis system."""
import time
from abc import ABC, abstractmethod
from typing import Dict, Optional, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from ..agent_context import AgentContext
    from ..gemini_client import GeminiClient

from ...utils.logger import get_logger

logger = get_logger(__name__)


class BaseAgent(ABC):
    """
    Abstract base class for specialized analysis agents.

    Each agent has its own cadence (how often it runs) and is responsible
    for a specific aspect of interview analysis.
    """

    # Agent name for logging and identification
    name: str = "base_agent"

    def __init__(
        self,
        llm_client: "GeminiClient",
        cadence_seconds: float = 20.0,
        context_size: Optional[int] = None
    ):
        """
        Initialize base agent.

        Args:
            llm_client: Shared Gemini client for LLM calls
            cadence_seconds: Minimum seconds between runs
            context_size: Number of utterances to include in context (None for all)
        """
        self.llm_client = llm_client
        self.cadence_seconds = cadence_seconds
        self.context_size = context_size
        self.last_run_time: float = 0.0
        self._enabled = True

    @property
    def enabled(self) -> bool:
        """Whether this agent is enabled."""
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._enabled = value

    def should_run(self) -> bool:
        """
        Check if this agent should run based on cadence.

        Returns:
            True if enough time has passed since last run
        """
        if not self._enabled:
            return False

        current_time = time.time()
        time_since_last = current_time - self.last_run_time
        return time_since_last >= self.cadence_seconds

    def mark_run(self) -> None:
        """Mark that this agent has run (update last_run_time)."""
        self.last_run_time = time.time()

    @abstractmethod
    def run(self, context: "AgentContext") -> Optional[Dict[str, Any]]:
        """
        Execute this agent's analysis.

        Args:
            context: Shared agent context with transcript and cumulative data

        Returns:
            Agent-specific analysis result, or None if nothing to report
        """
        pass

    @abstractmethod
    def get_system_prompt(self) -> str:
        """
        Get the system prompt for this agent.

        Returns:
            System prompt string specialized for this agent's task
        """
        pass

    def get_user_prompt(self, context: "AgentContext") -> str:
        """
        Build the user prompt for LLM call.

        Default implementation returns labeled transcript.
        Subclasses can override for custom formatting.

        Args:
            context: Shared agent context

        Returns:
            User prompt string
        """
        return context.get_labeled_transcript()

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(cadence={self.cadence_seconds}s, enabled={self._enabled})"

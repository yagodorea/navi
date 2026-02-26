"""Result aggregator for multi-agent analysis system."""
import time
from typing import Dict, List, Any, Optional

from ..utils.logger import get_logger

logger = get_logger(__name__)


class ResultAggregator:
    """
    Aggregates results from multiple agents into a unified output format.

    Merges outputs from topic analyzer, signal detector, inconsistency detector,
    and question suggester into a single WebSocket-compatible message.
    """

    def __init__(self):
        """Initialize result aggregator."""
        # Cache latest results from each agent
        self._topic_analysis: Optional[Dict[str, Any]] = None
        self._signal_detection: Optional[Dict[str, Any]] = None
        self._inconsistency_detection: Optional[Dict[str, Any]] = None
        self._question_suggestion: Optional[Dict[str, Any]] = None

        # Track when each agent last produced output
        self._last_update_times: Dict[str, float] = {}

    def update_topic_analysis(self, result: Dict[str, Any]) -> None:
        """Update cached topic analysis result."""
        if result:
            self._topic_analysis = result
            self._last_update_times["topic"] = time.time()

    def update_signal_detection(self, result: Dict[str, Any]) -> None:
        """Update cached signal detection result."""
        if result:
            self._signal_detection = result
            self._last_update_times["signal"] = time.time()

    def update_inconsistency_detection(self, result: Dict[str, Any]) -> None:
        """Update cached inconsistency detection result."""
        if result:
            self._inconsistency_detection = result
            self._last_update_times["inconsistency"] = time.time()

    def update_question_suggestion(self, result: Dict[str, Any]) -> None:
        """Update cached question suggestion result."""
        if result:
            self._question_suggestion = result
            self._last_update_times["question"] = time.time()

    def has_updates(self) -> bool:
        """Check if any agent has produced new results."""
        return any([
            self._topic_analysis,
            self._signal_detection,
            self._inconsistency_detection,
            self._question_suggestion
        ])

    def aggregate(self) -> Optional[Dict[str, Any]]:
        """
        Aggregate all cached results into unified output.

        Returns:
            Aggregated analysis message, or None if no updates
        """
        if not self.has_updates():
            return None

        result: Dict[str, Any] = {
            "type": "analysis",
            "mode": "advanced",
            "timestamp": time.time()
        }

        # Add topic analysis
        if self._topic_analysis:
            result["topic_analysis"] = {
                "current_theme": self._topic_analysis.get("current_theme", ""),
                "topics": self._topic_analysis.get("topics", [])
            }

        # Add signals (merge positive and negative)
        signals: Dict[str, List[str]] = {
            "positive": [],
            "negative": []
        }

        if self._signal_detection:
            signal_data = self._signal_detection.get("signals", {})
            signals["positive"].extend(signal_data.get("positive", []))
            signals["negative"].extend(signal_data.get("negative", []))

        if signals["positive"] or signals["negative"]:
            result["signals"] = signals

        # Add inconsistencies
        if self._inconsistency_detection:
            inconsistencies = self._inconsistency_detection.get("inconsistencies", [])
            if inconsistencies:
                result["inconsistencies"] = inconsistencies

        # Add suggested questions
        if self._question_suggestion:
            questions = self._question_suggestion.get("suggested_questions", [])
            if questions:
                result["suggested_questions"] = questions

        return result

    def aggregate_and_clear(self) -> Optional[Dict[str, Any]]:
        """
        Aggregate all cached results and clear the cache.

        Returns:
            Aggregated analysis message, or None if no updates
        """
        result = self.aggregate()
        self.clear()
        return result

    def clear(self) -> None:
        """Clear all cached results."""
        self._topic_analysis = None
        self._signal_detection = None
        self._inconsistency_detection = None
        self._question_suggestion = None
        self._last_update_times.clear()

    def get_agent_status(self) -> Dict[str, Any]:
        """
        Get status of cached results from each agent.

        Returns:
            Dict with status info for debugging
        """
        return {
            "topic_analysis": self._topic_analysis is not None,
            "signal_detection": self._signal_detection is not None,
            "inconsistency_detection": self._inconsistency_detection is not None,
            "question_suggestion": self._question_suggestion is not None,
            "last_update_times": self._last_update_times.copy()
        }

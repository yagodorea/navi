"""Shared context for multi-agent analysis system."""
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Any

from ..utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class Utterance:
    """Single utterance with speaker label."""
    text: str
    speaker_id: Optional[int]
    speaker_label: str  # "Interviewer", "Candidate", or "Unknown"
    timestamp: float


@dataclass
class AgentContext:
    """
    Shared context between agents in the multi-agent system.

    Contains:
    - Raw utterances from transcription
    - Labeled transcript (after speaker separation)
    - Cumulative data from all agents
    - Configuration and state
    """

    # Raw utterances from transcription
    utterances: List[Utterance] = field(default_factory=list)

    # Speaker separation state
    interviewer_id: Optional[int] = None
    candidate_id: Optional[int] = None
    speaker_labels_valid: bool = False

    # Cumulative data from agents
    topics: Set[str] = field(default_factory=set)
    positive_signals: List[str] = field(default_factory=list)
    negative_signals: List[str] = field(default_factory=list)
    inconsistencies: List[str] = field(default_factory=list)

    # Current theme from topic analyzer
    current_theme: str = ""

    # Suggested questions from question suggester
    suggested_questions: List[str] = field(default_factory=list)

    # Timestamps for tracking
    last_update_time: float = field(default_factory=time.time)
    utterances_since_last_analysis: int = 0

    # Unique speakers seen (for detecting when 2+ speakers have joined)
    unique_speaker_ids: Set[int] = field(default_factory=set)

    # Session metadata
    initial_context: Optional[str] = None

    def add_utterance(self, transcription: Dict[str, Any]) -> None:
        """
        Add a new utterance from transcription.

        Args:
            transcription: Transcription dict with text, speaker, timestamp
        """
        text = transcription.get("text", "").strip()
        if not text:
            return

        speaker_id = transcription.get("speaker")
        speaker_label = self._get_speaker_label(speaker_id)

        # Track unique speaker IDs
        if speaker_id is not None:
            is_new_speaker = speaker_id not in self.unique_speaker_ids
            self.unique_speaker_ids.add(speaker_id)
            if is_new_speaker:
                logger.info(
                    f"New speaker detected: Speaker {speaker_id} "
                    f"(total unique speakers: {len(self.unique_speaker_ids)})"
                )

        utterance = Utterance(
            text=text,
            speaker_id=speaker_id,
            speaker_label=speaker_label,
            timestamp=transcription.get("timestamp", time.time())
        )

        self.utterances.append(utterance)
        self.utterances_since_last_analysis += 1
        self.last_update_time = time.time()

    def _get_speaker_label(self, speaker_id: Optional[int]) -> str:
        """Get human-readable speaker label."""
        if not self.speaker_labels_valid or speaker_id is None:
            return "Unknown"
        if speaker_id == self.interviewer_id:
            return "Interviewer"
        if speaker_id == self.candidate_id:
            return "Candidate"
        return f"Speaker {speaker_id}"

    def update_speaker_labels(
        self,
        interviewer_id: Optional[int],
        candidate_id: Optional[int]
    ) -> None:
        """
        Update speaker labels after speaker separation.

        Args:
            interviewer_id: Speaker ID for interviewer
            candidate_id: Speaker ID for candidate
        """
        self.interviewer_id = interviewer_id
        self.candidate_id = candidate_id
        self.speaker_labels_valid = True

        # Re-label existing utterances
        for utterance in self.utterances:
            utterance.speaker_label = self._get_speaker_label(utterance.speaker_id)

        logger.info(
            f"Speaker labels updated: interviewer={interviewer_id}, candidate={candidate_id}"
        )

    def get_labeled_transcript(self, max_utterances: Optional[int] = None) -> str:
        """
        Get formatted transcript with speaker labels.

        Args:
            max_utterances: Maximum number of recent utterances (None for all)

        Returns:
            Formatted transcript string like:
            [Interviewer] - "What experience do you have?"
            [Candidate] - "I worked on distributed systems at..."
        """
        utterances_to_format = self.utterances
        if max_utterances is not None:
            utterances_to_format = self.utterances[-max_utterances:]

        lines = []
        for utt in utterances_to_format:
            lines.append(f'[{utt.speaker_label}] - "{utt.text}"')

        return "\n".join(lines)

    def get_cumulative_context(self) -> str:
        """
        Get summary of cumulative signals for context.

        Returns:
            Formatted cumulative context string
        """
        lines = []

        if self.topics:
            lines.append(f"Topics covered: {', '.join(sorted(self.topics))}")
        if self.positive_signals:
            lines.append(f"Positive signals identified: {len(self.positive_signals)}")
        if self.negative_signals:
            lines.append(f"Red flags identified: {len(self.negative_signals)}")
        if self.inconsistencies:
            lines.append(f"Inconsistencies found: {len(self.inconsistencies)}")

        return "\n".join(lines) if lines else ""

    def update_from_topic_analysis(self, analysis: Dict[str, Any]) -> None:
        """Update context from topic analyzer output."""
        if "topics" in analysis:
            self.topics.update(analysis["topics"])
        if "current_theme" in analysis:
            self.current_theme = analysis["current_theme"]

    def update_from_signal_detection(self, analysis: Dict[str, Any]) -> None:
        """Update context from signal detector output."""
        signals = analysis.get("signals", {})

        for signal in signals.get("positive", []):
            if signal not in self.positive_signals:
                self.positive_signals.append(signal)

        for signal in signals.get("negative", []):
            if signal not in self.negative_signals:
                self.negative_signals.append(signal)

    def update_from_inconsistency_detection(self, analysis: Dict[str, Any]) -> None:
        """Update context from inconsistency detector output."""
        for inconsistency in analysis.get("inconsistencies", []):
            if inconsistency not in self.inconsistencies:
                self.inconsistencies.append(inconsistency)

    def update_from_question_suggestion(self, analysis: Dict[str, Any]) -> None:
        """Update context from question suggester output."""
        self.suggested_questions = analysis.get("suggested_questions", [])

    def reset_utterances_since_analysis(self) -> None:
        """Reset counter for utterances since last analysis."""
        self.utterances_since_last_analysis = 0

    def get_utterance_count(self) -> int:
        """Get total number of utterances."""
        return len(self.utterances)

    def has_multiple_speakers(self) -> bool:
        """Check if at least 2 unique speakers have been detected."""
        return len(self.unique_speaker_ids) >= 2

    def get_unique_speaker_count(self) -> int:
        """Get the number of unique speakers detected so far."""
        return len(self.unique_speaker_ids)

    def get_summary(self) -> Dict[str, Any]:
        """
        Get cumulative summary for final report.

        Returns:
            Summary dict with all cumulative data
        """
        return {
            "topics": sorted(list(self.topics)),
            "positive_signals": self.positive_signals,
            "negative_signals": self.negative_signals,
            "inconsistencies": self.inconsistencies,
            "total_utterances": len(self.utterances)
        }

    def clear(self) -> None:
        """Clear all context data."""
        self.utterances.clear()
        self.topics.clear()
        self.positive_signals.clear()
        self.negative_signals.clear()
        self.inconsistencies.clear()
        self.suggested_questions.clear()
        self.current_theme = ""
        self.speaker_labels_valid = False
        self.interviewer_id = None
        self.candidate_id = None
        self.utterances_since_last_analysis = 0
        self.unique_speaker_ids.clear()

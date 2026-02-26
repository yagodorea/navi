"""Conversation context management for LLM analysis."""
from typing import Dict, List, Set, Optional
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ConversationContext:
    """Manages conversation context with sliding window and cumulative signal tracking."""

    def __init__(
        self,
        max_utterances: int = 20,
        send_utterances: int = 10
    ):
        """
        Initialize conversation context manager.

        Args:
            max_utterances: Maximum utterances to keep in buffer
            send_utterances: Number of recent utterances to send to LLM
        """
        self.max_utterances = max_utterances
        self.send_utterances = send_utterances
        self.utterances: List[Dict] = []

        # Cumulative tracking across entire interview
        self.cumulative_topics: Set[str] = set()
        self.cumulative_positive_signals: List[str] = []
        self.cumulative_negative_signals: List[str] = []
        self.cumulative_inconsistencies: List[str] = []

        # Speaker role mapping (0 = Interviewer, 1 = Candidate)
        self.interviewer_id: Optional[int] = None
        self.candidate_id: Optional[int] = None

        # Track utterances since last analysis
        self.utterances_since_last_analysis: int = 0

        logger.info(
            f"Conversation context initialized: buffer={max_utterances}, send={send_utterances}"
        )

    def add_utterance(self, transcription: Dict) -> None:
        """
        Add new utterance to context.

        Args:
            transcription: Transcription dict with text, speaker, timestamp
        """
        utterance = {
            'text': transcription['text'].strip(),
            'speaker': transcription.get('speaker'),
            'timestamp': transcription['timestamp']
        }

        self.utterances.append(utterance)
        self.utterances_since_last_analysis += 1

        # Maintain sliding window
        if len(self.utterances) > self.max_utterances:
            removed = self.utterances.pop(0)
            logger.debug(f"Context window full, removed oldest utterance")

    def get_recent_context(self) -> List[Dict]:
        """
        Get recent utterances for LLM analysis.

        Returns:
            List of recent utterances (last N)
        """
        return self.utterances[-self.send_utterances:]

    def _detect_speaker_roles(self) -> None:
        """Auto-detect who is Interviewer vs Candidate based on speaking order."""
        if self.interviewer_id is not None:
            return  # Already detected

        if len(self.utterances) < 2:
            return  # Need at least 2 utterances

        # First speaker is usually the Interviewer
        first_speaker = self.utterances[0]['speaker']
        if first_speaker is not None:
            self.interviewer_id = first_speaker
            # Find the other speaker
            for utt in self.utterances:
                if utt['speaker'] is not None and utt['speaker'] != first_speaker:
                    self.candidate_id = utt['speaker']
                    logger.info(f"Detected roles: Interviewer=Speaker {self.interviewer_id}, "
                               f"Candidate=Speaker {self.candidate_id}")
                    break

    def _get_speaker_label(self, speaker_id: Optional[int]) -> str:
        """
        Get human-readable speaker label.

        Args:
            speaker_id: Speaker ID from diarization

        Returns:
            "Interviewer", "Candidate", or "Unknown"
        """
        if speaker_id is None:
            return "Unknown"
        if speaker_id == self.interviewer_id:
            return "Interviewer"
        if speaker_id == self.candidate_id:
            return "Candidate"
        return f"Speaker {speaker_id}"

    def update_cumulative_signals(self, analysis: Dict) -> None:
        """
        Update cumulative signals and topics from LLM analysis.

        Args:
            analysis: Analysis dict from LLM
        """
        # Add new topics
        for topic in analysis.get('topics', []):
            self.cumulative_topics.add(topic)

        # Add new signals
        signals = analysis.get('signals', {})
        for signal in signals.get('positive', []):
            if signal not in self.cumulative_positive_signals:
                self.cumulative_positive_signals.append(signal)

        for signal in signals.get('negative', []):
            if signal not in self.cumulative_negative_signals:
                self.cumulative_negative_signals.append(signal)

        for inconsistency in signals.get('inconsistencies', []):
            if inconsistency not in self.cumulative_inconsistencies:
                self.cumulative_inconsistencies.append(inconsistency)

        logger.debug(f"Updated cumulative tracking: {len(self.cumulative_topics)} topics, "
                    f"{len(self.cumulative_positive_signals)} positive signals")

    def format_for_llm(self) -> str:
        """
        Format recent context for LLM prompt with cumulative signals.

        Returns:
            Formatted conversation string with cumulative context
        """
        self._detect_speaker_roles()
        recent = self.get_recent_context()

        if not recent:
            return ""

        lines = []

        # Add cumulative signals/topics if any exist
        if self.cumulative_topics or self.cumulative_positive_signals:
            lines.append("CUMULATIVE CONTEXT (already discussed):")
            if self.cumulative_topics:
                lines.append(f"Topics covered: {', '.join(sorted(self.cumulative_topics))}")
            if self.cumulative_positive_signals:
                lines.append(f"Positive signals identified: {len(self.cumulative_positive_signals)}")
            if self.cumulative_negative_signals:
                lines.append(f"Red flags identified: {len(self.cumulative_negative_signals)}")
            if self.cumulative_inconsistencies:
                lines.append(f"Inconsistencies found: {len(self.cumulative_inconsistencies)}")
            lines.append("")
            lines.append("RECENT CONVERSATION:")

        # Add recent utterances with role labels
        for utt in recent:
            speaker_label = self._get_speaker_label(utt['speaker'])
            lines.append(f"[{speaker_label}]: {utt['text']}")

        return "\n".join(lines)

    def get_utterance_count(self) -> int:
        """Get total number of utterances in context."""
        return len(self.utterances)

    def get_utterances_since_last_analysis(self) -> int:
        """Get number of utterances since last analysis."""
        return self.utterances_since_last_analysis

    def reset_utterances_since_last_analysis(self) -> None:
        """Reset counter for utterances since last analysis."""
        self.utterances_since_last_analysis = 0

    def get_speaker_distribution(self) -> Dict[int, int]:
        """
        Get distribution of utterances by speaker.

        Returns:
            Dict mapping speaker_id to utterance count
        """
        distribution: dict[int, int] = {}
        for utt in self.utterances:
            speaker = utt['speaker']
            if speaker is not None:
                distribution[speaker] = distribution.get(speaker, 0) + 1
        return distribution

    def get_cumulative_summary(self) -> Dict:
        """
        Get summary of cumulative signals and topics.

        Returns:
            Dict with cumulative interview data
        """
        return {
            'topics': sorted(list(self.cumulative_topics)),
            'positive_signals': self.cumulative_positive_signals,
            'negative_signals': self.cumulative_negative_signals,
            'inconsistencies': self.cumulative_inconsistencies,
            'total_utterances': len(self.utterances)
        }

    def clear(self) -> None:
        """Clear all utterances from context."""
        self.utterances.clear()
        logger.info("Conversation context cleared")

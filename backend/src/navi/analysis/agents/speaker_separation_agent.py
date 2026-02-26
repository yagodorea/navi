"""Speaker Separation Agent - Corrects diarization errors and identifies speakers."""
import json
from typing import Dict, Optional, Any, List, TYPE_CHECKING

from google.genai import types

if TYPE_CHECKING:
    from ..agent_context import AgentContext
    from ..gemini_client import GeminiClient

from .base_agent import BaseAgent
from ...system_prompts.agent_prompts import SPEAKER_SEPARATION_SYSTEM_PROMPT
from ...utils.logger import get_logger

logger = get_logger(__name__)


class SpeakerSeparationAgent(BaseAgent):
    """
    Agent responsible for correcting diarization errors and identifying speakers.

    The transcription engine's speaker diarization frequently makes mistakes.
    This agent analyzes conversational context to:
    1. Identify which speaker ID corresponds to interviewer vs candidate
    2. Correct individual utterances that were mis-labeled by the diarizer
    3. Continuously monitor for new diarization errors as conversation progresses
    """

    name = "speaker_separation"

    def __init__(
        self,
        llm_client: "GeminiClient",
        cadence_seconds: float = 30.0,
        context: Optional["AgentContext"] = None
    ):
        """
        Initialize speaker separation agent.

        Args:
            llm_client: Shared Gemini client
            cadence_seconds: Minimum seconds between runs
            context: Reference to shared agent context (for checking readiness)
        """
        super().__init__(llm_client, cadence_seconds)
        self._identification_done = False
        self._confidence = "low"
        self._last_processed_count = 0
        self._context = context

    def should_run(self) -> bool:
        """
        Override to run when:
        1. At least 2 speakers have been detected (ready == True)
        2. Speaker labels not yet identified (high priority)
        3. New utterances have arrived since last check (continuous correction)
        4. Confidence is low and enough time has passed

        Returns:
            True if should run
        """
        if not self._enabled:
            return False

        # Don't run until at least 2 speakers have been detected
        if not self.ready:
            return False

        # Always try if not yet identified
        if not self._identification_done:
            return True

        # Run periodically to catch new diarization errors
        return super().should_run()

    def get_system_prompt(self) -> str:
        """Get speaker separation system prompt."""
        return SPEAKER_SEPARATION_SYSTEM_PROMPT

    def run(self, context: "AgentContext") -> Optional[Dict[str, Any]]:
        """
        Analyze transcript and correct diarization errors.

        Args:
            context: Shared agent context

        Returns:
            Speaker identification and corrections, or None
        """
        utterance_count = context.get_utterance_count()

        # Need at least a few utterances to identify speakers
        if utterance_count < 4:
            logger.debug("Not enough utterances for speaker separation")
            return None

        try:
            # Build transcript with indices for correction references
            transcript_lines = []
            for idx, utt in enumerate(context.utterances):
                speaker_label = f"Speaker {utt.speaker_id}" if utt.speaker_id is not None else "Unknown"
                transcript_lines.append(f'[{idx}] [{speaker_label}] - "{utt.text}"')

            transcript = "\n".join(transcript_lines)

            user_prompt = f"""Analyze this interview transcript from an automatic diarization system.
The speaker IDs may be INCORRECT. Your job is to:
1. Determine which speaker ID is the Interviewer and which is the Candidate
2. Identify any utterances where the diarization made a mistake

TRANSCRIPT (format: [index] [Speaker ID]: text):
{transcript}

Analyze the CONTENT of each utterance to determine who really said it.
Return corrections for any mis-labeled utterances."""

            # Make LLM call using the client
            response = self.llm_client.client.models.generate_content(
                model=self.llm_client.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.3,
                    top_p=0.95,
                    top_k=40,
                    max_output_tokens=1024,
                    system_instruction=self.get_system_prompt()
                )
            )

            response_text = (response.text or "").strip()

            # Parse JSON response
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()

            result = json.loads(response_text)

            interviewer_id = result.get("interviewer_id")
            candidate_id = result.get("candidate_id")
            confidence = result.get("confidence", "low")
            corrections = result.get("corrections", [])

            # Update speaker role mapping
            if interviewer_id is not None and candidate_id is not None:
                context.update_speaker_labels(interviewer_id, candidate_id)
                self._identification_done = True
                self._confidence = confidence

                logger.info(
                    f"Speaker identification: interviewer={interviewer_id}, "
                    f"candidate={candidate_id}, confidence={confidence}"
                )

            # Apply corrections to individual utterances
            if corrections:
                self._apply_corrections(context, corrections)

            self._last_processed_count = utterance_count
            self.mark_run()
            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse speaker separation response: {e}")
            self.mark_run()
            return None
        except Exception as e:
            logger.error(f"Speaker separation error: {e}", exc_info=True)
            self.mark_run()
            return None

    def _apply_corrections(
        self,
        context: "AgentContext",
        corrections: List[Dict[str, Any]]
    ) -> None:
        """
        Apply diarization corrections to utterances.

        Args:
            context: Agent context with utterances
            corrections: List of corrections from LLM
        """
        corrected_count = 0

        for correction in corrections:
            try:
                idx = correction.get("utterance_index")
                corrected_speaker = correction.get("corrected_speaker")
                reason = correction.get("reason", "")

                if idx is None or corrected_speaker is None:
                    continue

                if 0 <= idx < len(context.utterances):
                    utterance = context.utterances[idx]
                    original = utterance.speaker_id

                    # Update the speaker ID
                    utterance.speaker_id = corrected_speaker

                    # Update the label based on role mapping
                    if corrected_speaker == context.interviewer_id:
                        utterance.speaker_label = "Interviewer"
                    elif corrected_speaker == context.candidate_id:
                        utterance.speaker_label = "Candidate"
                    else:
                        utterance.speaker_label = f"Speaker {corrected_speaker}"

                    corrected_count += 1
                    logger.debug(
                        f"Corrected utterance {idx}: Speaker {original} -> {corrected_speaker} ({reason})"
                    )

            except Exception as e:
                logger.warning(f"Failed to apply correction: {e}")

        if corrected_count > 0:
            logger.info(f"Applied {corrected_count} diarization corrections")

    @property
    def ready(self) -> bool:
        """
        Whether the agent is ready to perform speaker separation.

        Returns True only when at least 2 unique speakers have been detected
        in the conversation. Before that, there's nothing meaningful to analyze.
        """
        if self._context is None:
            return False
        return self._context.has_multiple_speakers()

    @property
    def is_identification_done(self) -> bool:
        """Whether speaker identification has been completed."""
        return self._identification_done

    @property
    def identification_confidence(self) -> str:
        """Confidence level of speaker identification."""
        return self._confidence

    def set_context(self, context: "AgentContext") -> None:
        """Set the context reference for readiness checking."""
        self._context = context

"""Signal Detector Agent - Finds positive and negative signals."""
import json
from typing import Dict, Optional, Any, TYPE_CHECKING

from google.genai import types

if TYPE_CHECKING:
    from ..agent_context import AgentContext
    from ..gemini_client import GeminiClient

from .base_agent import BaseAgent
from ...system_prompts.agent_prompts import SIGNAL_DETECTOR_SYSTEM_PROMPT
from ...utils.logger import get_logger

logger = get_logger(__name__)


class SignalDetectorAgent(BaseAgent):
    """
    Agent responsible for detecting positive and negative signals.

    Identifies genuine knowledge signals, red flags, and surface-level
    claims vs. deep expertise.
    """

    name = "signal_detector"

    def __init__(
        self,
        llm_client: "GeminiClient",
        cadence_seconds: float = 20.0,
        context_size: int = 10
    ):
        """
        Initialize signal detector agent.

        Args:
            llm_client: Shared Gemini client
            cadence_seconds: Minimum seconds between runs
            context_size: Number of utterances to include in context
        """
        super().__init__(llm_client, cadence_seconds, context_size)

    def get_system_prompt(self) -> str:
        """Get signal detector system prompt."""
        return SIGNAL_DETECTOR_SYSTEM_PROMPT

    def run(self, context: "AgentContext") -> Optional[Dict[str, Any]]:
        """
        Analyze transcript for positive and negative signals.

        Args:
            context: Shared agent context

        Returns:
            Signal detection result or None
        """
        # Need labeled transcript with speaker roles
        if not context.speaker_labels_valid:
            logger.debug("Waiting for speaker labels before signal detection")
            return None

        # Need enough utterances
        if context.get_utterance_count() < 4:
            return None

        try:
            # Build prompt focusing on recent candidate statements
            transcript = context.get_labeled_transcript(max_utterances=self.context_size)

            # Include existing signal counts for context
            existing_positive = len(context.positive_signals)
            existing_negative = len(context.negative_signals)

            user_prompt = f"""SIGNAL COUNTS SO FAR:
- Positive signals identified: {existing_positive}
- Red flags identified: {existing_negative}

RECENT CONVERSATION:
{transcript}

Detect NEW positive signals (genuine expertise) and negative signals (red flags).
Be SELECTIVE - only flag clear, specific signals. Return ONLY valid JSON."""

            # Make LLM call using the client
            response = self.llm_client.client.models.generate_content(
                model=self.llm_client.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.5,
                    top_p=0.95,
                    top_k=40,
                    max_output_tokens=512,
                    system_instruction=self.get_system_prompt()
                )
            )

            response_text = (response.text or "").strip()

            # Handle empty response
            if not response_text or response_text in ['{}', 'null', '']:
                logger.debug("Signal detector: no new signals")
                self.mark_run()
                return None

            # Parse JSON response
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()

            result = json.loads(response_text)

            if result:
                signals = result.get('signals', {})
                pos_count = len(signals.get('positive', []))
                neg_count = len(signals.get('negative', []))
                if pos_count > 0 or neg_count > 0:
                    logger.info(
                        f"Signal detection: +{pos_count} positive, -{neg_count} negative"
                    )

            self.mark_run()
            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse signal detection response: {e}")
            self.mark_run()
            return None
        except Exception as e:
            logger.error(f"Signal detection error: {e}", exc_info=True)
            self.mark_run()
            return None

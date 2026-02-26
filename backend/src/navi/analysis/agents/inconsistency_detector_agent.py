"""Inconsistency Detector Agent - Finds contradictions."""
import json
from typing import Dict, Optional, Any, TYPE_CHECKING

from google.genai import types

if TYPE_CHECKING:
    from ..agent_context import AgentContext
    from ..gemini_client import GeminiClient

from .base_agent import BaseAgent
from ...system_prompts.agent_prompts import INCONSISTENCY_DETECTOR_SYSTEM_PROMPT
from ...utils.logger import get_logger

logger = get_logger(__name__)


class InconsistencyDetectorAgent(BaseAgent):
    """
    Agent responsible for detecting contradictions and inconsistencies.

    Identifies conflicts between:
    - Current statements vs. resume/profile
    - Current statements vs. earlier statements
    - Technical claims vs. demonstrated knowledge
    """

    name = "inconsistency_detector"

    def __init__(
        self,
        llm_client: "GeminiClient",
        cadence_seconds: float = 20.0,
        context_size: int = 20
    ):
        """
        Initialize inconsistency detector agent.

        Args:
            llm_client: Shared Gemini client
            cadence_seconds: Minimum seconds between runs
            context_size: Number of utterances to include in context
        """
        super().__init__(llm_client, cadence_seconds, context_size)

    def get_system_prompt(self) -> str:
        """Get inconsistency detector system prompt."""
        return INCONSISTENCY_DETECTOR_SYSTEM_PROMPT

    def run(self, context: "AgentContext") -> Optional[Dict[str, Any]]:
        """
        Analyze transcript for contradictions and inconsistencies.

        Args:
            context: Shared agent context

        Returns:
            Inconsistency detection result or None
        """
        # Need labeled transcript with speaker roles
        if not context.speaker_labels_valid:
            logger.debug("Waiting for speaker labels before inconsistency detection")
            return None

        # Need enough utterances to detect inconsistencies
        if context.get_utterance_count() < 6:
            return None

        try:
            # Get fuller context for detecting inconsistencies
            # Need to see more of the conversation
            transcript = context.get_labeled_transcript(max_utterances=self.context_size)

            # Include initial context if available (resume, etc.)
            initial_ctx = ""
            if context.initial_context:
                initial_ctx = f"""INITIAL CONTEXT (Resume/Profile):
{context.initial_context[:1000]}

"""

            # Include existing inconsistencies
            existing = context.inconsistencies
            existing_str = ""
            if existing:
                existing_str = f"""ALREADY IDENTIFIED INCONSISTENCIES:
{chr(10).join(f'- {i}' for i in existing)}

"""

            user_prompt = f"""{initial_ctx}{existing_str}FULL CONVERSATION SO FAR:
{transcript}

Look for NEW contradictions or inconsistencies. Only flag CLEAR conflicts.
Return ONLY valid JSON."""

            # Make LLM call using the client
            response = self.llm_client.client.models.generate_content(
                model=self.llm_client.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.3,  # Lower temperature for more conservative detection
                    top_p=0.95,
                    top_k=40,
                    max_output_tokens=512,
                    system_instruction=self.get_system_prompt()
                )
            )

            response_text = (response.text or "").strip()

            # Handle empty response
            if not response_text or response_text in ['{}', 'null', '']:
                logger.debug("Inconsistency detector: no new inconsistencies")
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
                inconsistencies = result.get('inconsistencies', [])
                if inconsistencies:
                    logger.info(
                        f"Inconsistency detection: found {len(inconsistencies)} new"
                    )

            self.mark_run()
            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse inconsistency detection response: {e}")
            self.mark_run()
            return None
        except Exception as e:
            logger.error(f"Inconsistency detection error: {e}", exc_info=True)
            self.mark_run()
            return None

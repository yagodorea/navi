"""Topic Analyzer Agent - Tracks themes and topic coverage."""
import json
from typing import Dict, Optional, Any, TYPE_CHECKING

from google.genai import types

if TYPE_CHECKING:
    from ..agent_context import AgentContext
    from ..gemini_client import GeminiClient

from .base_agent import BaseAgent
from ...system_prompts.agent_prompts import TOPIC_ANALYZER_SYSTEM_PROMPT
from ...utils.logger import get_logger

logger = get_logger(__name__)


class TopicAnalyzerAgent(BaseAgent):
    """
    Agent responsible for tracking discussion topics and themes.

    Identifies technical topics, soft skills areas, and maintains
    awareness of what has been covered vs. gaps.
    """

    name = "topic_analyzer"

    def __init__(
        self,
        llm_client: "GeminiClient",
        cadence_seconds: float = 120.0,  # 2 minutes
        context_size: int = 15
    ):
        """
        Initialize topic analyzer agent.

        Args:
            llm_client: Shared Gemini client
            cadence_seconds: Minimum seconds between runs (default 2 min)
            context_size: Number of utterances to include in context
        """
        super().__init__(llm_client, cadence_seconds, context_size)

    def get_system_prompt(self) -> str:
        """Get topic analyzer system prompt."""
        return TOPIC_ANALYZER_SYSTEM_PROMPT

    def run(self, context: "AgentContext") -> Optional[Dict[str, Any]]:
        """
        Analyze transcript for topics and themes.

        Args:
            context: Shared agent context

        Returns:
            Topic analysis result or None
        """
        # Need labeled transcript
        if not context.speaker_labels_valid:
            logger.debug("Waiting for speaker labels before topic analysis")
            return None

        # Need enough utterances
        if context.get_utterance_count() < 4:
            return None

        try:
            # Build prompt with cumulative context
            cumulative = context.get_cumulative_context()
            transcript = context.get_labeled_transcript(max_utterances=self.context_size)

            user_prompt = f"""ALREADY COVERED TOPICS:
{cumulative if cumulative else "None yet"}

RECENT CONVERSATION:
{transcript}

Identify NEW topics and the current discussion theme. Return ONLY valid JSON."""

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
                logger.debug("Topic analyzer: no new topics")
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
                logger.info(
                    f"Topic analysis: theme='{result.get('current_theme', '')}', "
                    f"topics={result.get('topics', [])}"
                )

            self.mark_run()
            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse topic analysis response: {e}")
            self.mark_run()
            return None
        except Exception as e:
            logger.error(f"Topic analysis error: {e}", exc_info=True)
            self.mark_run()
            return None

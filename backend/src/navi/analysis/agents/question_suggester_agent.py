"""Question Suggester Agent - Generates follow-up questions."""
import json
from typing import Dict, Optional, Any, TYPE_CHECKING

from google.genai import types

if TYPE_CHECKING:
    from ..agent_context import AgentContext
    from ..gemini_client import GeminiClient

from .base_agent import BaseAgent
from ...system_prompts.agent_prompts import QUESTION_SUGGESTER_SYSTEM_PROMPT
from ...utils.logger import get_logger

logger = get_logger(__name__)


class QuestionSuggesterAgent(BaseAgent):
    """
    Agent responsible for suggesting follow-up questions.

    Generates questions that:
    - Drill down on vague claims
    - Test depth of expertise
    - Verify potential inconsistencies
    - Fill gaps in coverage
    """

    name = "question_suggester"

    def __init__(
        self,
        llm_client: "GeminiClient",
        cadence_seconds: float = 60.0,  # 1 minute
        context_size: int = 15
    ):
        """
        Initialize question suggester agent.

        Args:
            llm_client: Shared Gemini client
            cadence_seconds: Minimum seconds between runs (default 1 min)
            context_size: Number of utterances to include in context
        """
        super().__init__(llm_client, cadence_seconds, context_size)

    def get_system_prompt(self) -> str:
        """Get question suggester system prompt."""
        return QUESTION_SUGGESTER_SYSTEM_PROMPT

    def run(self, context: "AgentContext") -> Optional[Dict[str, Any]]:
        """
        Generate follow-up questions based on conversation.

        Args:
            context: Shared agent context

        Returns:
            Question suggestion result or None
        """
        # Need labeled transcript with speaker roles
        if not context.speaker_labels_valid:
            logger.debug("Waiting for speaker labels before question suggestion")
            return None

        # Need enough utterances
        if context.get_utterance_count() < 4:
            return None

        try:
            # Build comprehensive context for question generation
            transcript = context.get_labeled_transcript(max_utterances=self.context_size)

            # Include signals and inconsistencies for targeted questions
            signals_context = ""
            if context.positive_signals or context.negative_signals:
                signals_context = """SIGNALS IDENTIFIED:
"""
                if context.positive_signals:
                    signals_context += f"Positive (to probe deeper): {context.positive_signals[-3:]}\n"
                if context.negative_signals:
                    signals_context += f"Red flags (to verify): {context.negative_signals[-3:]}\n"
                signals_context += "\n"

            inconsistencies_context = ""
            if context.inconsistencies:
                inconsistencies_context = f"""INCONSISTENCIES TO PROBE:
{chr(10).join(f'- {i}' for i in context.inconsistencies[-3:])}

"""

            topics_context = ""
            if context.topics:
                topics_context = f"Topics covered: {', '.join(sorted(context.topics))}\n\n"

            user_prompt = f"""{topics_context}{signals_context}{inconsistencies_context}RECENT CONVERSATION:
{transcript}

Suggest 2-4 targeted follow-up questions that probe depth or verify claims.
Questions should be SPECIFIC to what was discussed. Return ONLY valid JSON."""

            # Make LLM call using the client
            response = self.llm_client.client.models.generate_content(
                model=self.llm_client.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.7,  # Higher temperature for creative questions
                    top_p=0.95,
                    top_k=40,
                    max_output_tokens=512,
                    system_instruction=self.get_system_prompt()
                )
            )

            response_text = (response.text or "").strip()

            # Handle empty response
            if not response_text or response_text in ['{}', 'null', '']:
                logger.debug("Question suggester: no new questions")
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
                questions = result.get('suggested_questions', [])
                if questions:
                    logger.info(
                        f"Question suggester: generated {len(questions)} questions"
                    )

            self.mark_run()
            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse question suggestion response: {e}")
            self.mark_run()
            return None
        except Exception as e:
            logger.error(f"Question suggestion error: {e}", exc_info=True)
            self.mark_run()
            return None

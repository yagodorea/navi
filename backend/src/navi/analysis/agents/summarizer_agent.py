"""Summarizer Agent - Generates final interview summary."""
import json
from typing import Dict, Optional, Any, TYPE_CHECKING

from google.genai import types

if TYPE_CHECKING:
    from ..agent_context import AgentContext
    from ..gemini_client import GeminiClient

from .base_agent import BaseAgent
from ...system_prompts.agent_prompts import SUMMARIZER_SYSTEM_PROMPT
from ...utils.logger import get_logger

logger = get_logger(__name__)


class SummarizerAgent(BaseAgent):
    """
    Agent responsible for generating the final interview summary.

    This agent runs at the end of the interview session to provide:
    - Overall assessment and recommendation
    - Technical strengths with evidence
    - Technical concerns and red flags
    - Soft skills observations
    - Follow-up recommendations
    """

    name = "summarizer"

    def __init__(
        self,
        llm_client: "GeminiClient",
        cadence_seconds: float = 0.0  # No cadence - runs on demand only
    ):
        """
        Initialize summarizer agent.

        Args:
            llm_client: Shared Gemini client
            cadence_seconds: Not used - summarizer runs on demand
        """
        super().__init__(llm_client, cadence_seconds)

    def should_run(self) -> bool:
        """
        Summarizer should not run automatically.

        Returns:
            Always False - call run() directly when needed
        """
        return False

    def get_system_prompt(self) -> str:
        """Get summarizer system prompt."""
        return SUMMARIZER_SYSTEM_PROMPT

    def run(self, context: "AgentContext") -> Optional[Dict[str, Any]]:
        """
        Generate final interview summary.

        Args:
            context: Shared agent context with full interview data

        Returns:
            Final summary result or None
        """
        # Need some conversation to summarize
        if context.get_utterance_count() < 4:
            logger.warning("Not enough conversation data for summary")
            return None

        try:
            # Build comprehensive prompt with all available data
            transcript = context.get_labeled_transcript()

            # Include initial context if available
            initial_ctx = ""
            if context.initial_context:
                initial_ctx = f"""INITIAL CONTEXT (Resume/Job Description):
{context.initial_context[:2000]}

"""

            # Include cumulative signals
            signals_summary = ""
            if context.positive_signals or context.negative_signals:
                signals_summary = """SIGNALS IDENTIFIED DURING INTERVIEW:
"""
                if context.positive_signals:
                    signals_summary += "Positive signals:\n"
                    for sig in context.positive_signals:
                        signals_summary += f"  - {sig}\n"
                if context.negative_signals:
                    signals_summary += "Red flags:\n"
                    for sig in context.negative_signals:
                        signals_summary += f"  - {sig}\n"
                signals_summary += "\n"

            # Include inconsistencies
            inconsistencies_summary = ""
            if context.inconsistencies:
                inconsistencies_summary = "INCONSISTENCIES FOUND:\n"
                for inc in context.inconsistencies:
                    inconsistencies_summary += f"  - {inc}\n"
                inconsistencies_summary += "\n"

            # Topics covered
            topics_summary = ""
            if context.topics:
                topics_summary = f"TOPICS DISCUSSED: {', '.join(sorted(context.topics))}\n\n"

            user_prompt = f"""{initial_ctx}{topics_summary}{signals_summary}{inconsistencies_summary}FULL INTERVIEW TRANSCRIPT:
{transcript}

Based on the above, provide a comprehensive final interview summary.
Return ONLY valid JSON."""

            # Make LLM call with higher token limit for summary
            response = self.llm_client.client.models.generate_content(
                model=self.llm_client.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.5,
                    top_p=0.95,
                    top_k=40,
                    max_output_tokens=2048,  # Larger for comprehensive summary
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

            if result:
                assessment = result.get("overall_assessment", {})
                logger.info(
                    f"Summary generated: recommendation={assessment.get('recommendation', 'unknown')}, "
                    f"confidence={assessment.get('confidence', 'unknown')}"
                )

            self.mark_run()
            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse summary response: {e}")
            self.mark_run()
            return None
        except Exception as e:
            logger.error(f"Summary generation error: {e}", exc_info=True)
            self.mark_run()
            return None

    def generate_summary(self, context: "AgentContext") -> Dict[str, Any]:
        """
        Public method to generate summary (alias for run).

        Args:
            context: Shared agent context

        Returns:
            Summary dict (may be empty if generation fails)
        """
        result = self.run(context)
        if result:
            return result

        # Return basic summary from context if LLM fails
        return context.get_summary()

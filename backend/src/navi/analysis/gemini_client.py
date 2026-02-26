"""Gemini API client for LLM analysis."""
import json
import time
from typing import Dict, Optional

from google import genai
from google.genai import types
from tenacity import retry, stop_after_attempt, wait_exponential

from ..utils.logger import get_logger
from ..system_prompts import (
    INTERVIEW_ANALYSIS_SYSTEM_PROMPT,
    INITIAL_CONTEXT_USER_PROMPT_TEMPLATE,
    CONVERSATION_ANALYSIS_USER_PROMPT_TEMPLATE,
)

logger = get_logger(__name__)


class GeminiClient:
    """Client for Gemini API with error handling and retry logic."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.0-flash",
        timeout: float = 10.0,
        custom_system_prompt: Optional[str] = None
    ):
        """
        Initialize Gemini client.

        Args:
            api_key: Gemini API key
            model: Model name
            timeout: Request timeout in seconds
            custom_system_prompt: Optional custom system prompt to override the default
        """
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

        # Token usage tracking
        self.total_input_tokens = 0
        self.total_output_tokens = 0

        # Use custom system prompt if provided, otherwise use default
        self.system_prompt = custom_system_prompt or INTERVIEW_ANALYSIS_SYSTEM_PROMPT

        # Initialize Gemini client
        try:
            self.client = genai.Client(api_key=api_key)
            prompt_type = "custom" if custom_system_prompt else "default"
            logger.info(f"Gemini client initialized with model: {model}, prompt: {prompt_type}")
        except ImportError:
            logger.error("google-genai not installed. Run: pip install google-genai")
            raise
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client: {e}")
            raise

    def _create_config(
        self,
        temperature: float = 0.7,
        top_p: float = 0.95,
        top_k: int = 40,
        max_output_tokens: int = 1024,
        system_instruction: Optional[str] = None
    ) -> types.GenerateContentConfig:
        """Create a GenerateContentConfig with the given parameters."""
        return types.GenerateContentConfig(
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
            system_instruction=system_instruction or self.system_prompt
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    def analyze_initial_context(
        self,
        context: str
    ) -> Optional[Dict]:
        """
        Analyze initial interview context (pre-interview).

        Args:
            context: Initial context containing company, team, role, and candidate info

        Returns:
            Initial analysis dict with starter questions or None if failed
        """
        response_text: str = ""
        try:
            start_time = time.time()

            # Build initial context message
            user_message = INITIAL_CONTEXT_USER_PROMPT_TEMPLATE.format(context=context)

            # Call Gemini API
            response = self.client.models.generate_content(
                model=self.model,
                contents=user_message,
                config=self._create_config()
            )

            elapsed = time.time() - start_time

            # Extract JSON from response
            response_text = (response.text or "").strip()

            # Remove markdown code blocks if present
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()

            # Parse JSON
            analysis = json.loads(response_text)

            # Track token usage
            input_tokens = len(user_message.split()) * 1.3
            output_tokens = len(response_text.split()) * 1.3
            self.total_input_tokens += int(input_tokens)
            self.total_output_tokens += int(output_tokens)

            cost = (
                (self.total_input_tokens * 0.075 / 1_000_000) +
                (self.total_output_tokens * 0.30 / 1_000_000)
            )

            logger.info(
                f"Initial context analysis completed in {elapsed:.2f}s | "
                f"Tokens: ~{int(input_tokens)} in, ~{int(output_tokens)} out | "
                f"Total cost: ${cost:.4f}"
            )

            return analysis

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.error(f"Response text: {response_text if response_text else 'N/A'}")

            # Try to extract and fix common JSON issues
            if response_text:
                try:
                    # Sometimes LLM adds extra text before/after JSON
                    import re
                    json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                    if json_match:
                        cleaned_json = json_match.group(0)
                        analysis = json.loads(cleaned_json)
                        logger.info("Successfully parsed JSON after cleaning")
                        return analysis
                except Exception as cleanup_error:
                    logger.error(f"JSON cleanup also failed: {cleanup_error}")

            return None
        except Exception as e:
            logger.error(f"Gemini API error: {e}", exc_info=True)
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    def analyze_conversation(
        self,
        conversation_history: str
    ) -> Optional[Dict]:
        """
        Analyze conversation and return insights.

        Args:
            conversation_history: Formatted conversation transcript

        Returns:
            Analysis dict or None if failed
        """
        response_text: str = ""
        try:
            start_time = time.time()

            # Build user message
            user_message = CONVERSATION_ANALYSIS_USER_PROMPT_TEMPLATE.format(
                conversation_history=conversation_history
            )

            # Call Gemini API
            response = self.client.models.generate_content(
                model=self.model,
                contents=user_message,
                config=self._create_config()
            )

            elapsed = time.time() - start_time

            # Extract JSON from response
            response_text = (response.text or "").strip()

            # Handle empty responses (LLM may return nothing if no new insights)
            if not response_text or response_text.lower() in ['none', 'null', '{}', '']:
                logger.info("LLM returned empty response (no new insights)")
                return None

            # Remove markdown code blocks if present
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()

            # Parse JSON
            analysis = json.loads(response_text)

            # Track token usage (approximation for Gemini)
            input_tokens = len(user_message.split()) * 1.3  # Rough estimate
            output_tokens = len(response_text.split()) * 1.3
            self.total_input_tokens += int(input_tokens)
            self.total_output_tokens += int(output_tokens)

            # Calculate cost
            cost = (
                (self.total_input_tokens * 0.075 / 1_000_000) +
                (self.total_output_tokens * 0.30 / 1_000_000)
            )

            logger.info(
                f"LLM analysis completed in {elapsed:.2f}s | "
                f"Tokens: ~{int(input_tokens)} in, ~{int(output_tokens)} out | "
                f"Total cost: ${cost:.4f}"
            )

            return analysis

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.debug(f"Response text: {response_text}")
            return None
        except Exception as e:
            logger.error(f"Gemini API error: {e}", exc_info=True)
            raise

    def get_cost_summary(self) -> Dict:
        """Get token usage and cost summary."""
        cost = (
            (self.total_input_tokens * 0.075 / 1_000_000) +
            (self.total_output_tokens * 0.30 / 1_000_000)
        )
        return {
            "input_tokens": self.total_input_tokens,
            "output_tokens": self.total_output_tokens,
            "total_cost": cost
        }

"""Main LLM analyzer with trigger logic and async execution."""
import time
import threading
from typing import Dict, Optional, Callable, TYPE_CHECKING
from concurrent.futures import ThreadPoolExecutor
from .gemini_client import GeminiClient
from .conversation_context import ConversationContext
from ..config import LLMAnalysisConfig
from ..utils.logger import get_logger

if TYPE_CHECKING:
    from .agent_orchestrator import AgentOrchestrator

logger = get_logger("navi")


class LLMAnalyzer:
    """
    Main LLM analysis orchestrator.

    Manages conversation context, triggers analysis at optimal times,
    and executes LLM calls asynchronously.
    """

    def __init__(
        self,
        config: LLMAnalysisConfig,
        analysis_callback: Optional[Callable[[Dict], None]] = None,
        custom_system_prompt: Optional[str] = None,
        initial_context: Optional[str] = None
    ):
        """
        Initialize LLM analyzer.

        Args:
            config: LLM analysis configuration
            analysis_callback: Callback to receive analysis results
            custom_system_prompt: Optional custom system prompt to override the default
            initial_context: Optional initial context for advanced mode agents
        """
        self.config = config
        self.enabled = config.enabled
        self.analysis_callback = analysis_callback
        self.custom_system_prompt = custom_system_prompt
        self.mode = config.mode  # "standard" or "advanced"

        # Standard mode context (only initialized in standard mode)
        self.context: ConversationContext

        # Advanced mode orchestrator (initialized if mode is advanced)
        self._orchestrator: Optional["AgentOrchestrator"] = None

        if not self.enabled:
            logger.info("LLM analysis disabled")
            return

        # Initialize LLM client
        try:
            if config.provider == "gemini":
                if not config.gemini_api_key:
                    logger.error("Gemini API key not configured. Set GEMINI_API_KEY env var.")
                    self.enabled = False
                    return

                self.llm_client = GeminiClient(
                    api_key=config.gemini_api_key,
                    model=config.gemini_model,
                    timeout=config.request_timeout_seconds,
                    custom_system_prompt=custom_system_prompt
                )
            else:
                logger.error(f"Unsupported LLM provider: {config.provider}")
                self.enabled = False
                return

        except Exception as e:
            logger.error(f"Failed to initialize LLM client: {e}")
            self.enabled = False
            return

        # Initialize based on mode
        if self.mode == "advanced":
            self._init_advanced_mode(initial_context)
        else:
            self._init_standard_mode()

        logger.info(
            f"LLM analyzer initialized: mode={self.mode}, provider={config.provider}, "
            f"model={config.gemini_model}"
        )

    def _init_standard_mode(self) -> None:
        """Initialize standard mode (original behavior)."""
        # Initialize conversation context
        self.context = ConversationContext(
            max_utterances=self.config.max_context_utterances,
            send_utterances=self.config.context_utterances_to_send
        )

        # Trigger state
        self.last_analysis_time = time.time()
        self.last_request_time = time.time()

        # Thread pool for async LLM calls
        self.executor = ThreadPoolExecutor(
            max_workers=self.config.max_concurrent_requests,
            thread_name_prefix="llm_analyzer"
        )

        # Lock for thread safety
        self.lock = threading.Lock()

        logger.info(
            f"Standard mode: triggers: {self.config.utterances_between_analysis} utterances "
            f"or {self.config.max_seconds_between_analysis}s"
        )

    def _init_advanced_mode(self, initial_context: Optional[str] = None) -> None:
        """Initialize advanced multi-agent mode."""
        from .agent_orchestrator import AgentOrchestrator

        self._orchestrator = AgentOrchestrator(
            llm_client=self.llm_client,
            config=self.config,
            analysis_callback=self.analysis_callback,
            initial_context=initial_context
        )

        # Note: In advanced mode, context is managed by the orchestrator.
        # self.context is only used in standard mode.
        self.lock = threading.Lock()

        logger.info(
            f"Advanced mode: {len(self._orchestrator.agents)} agents initialized"
        )

    def analyze_initial_context(self, context: str) -> Optional[Dict]:
        """
        Analyze initial interview context (pre-interview phase).

        Args:
            context: Initial context containing company, team, role, and candidate info

        Returns:
            Initial analysis dict with starter questions or None if failed
        """
        if not self.enabled:
            logger.warning("LLM analysis is disabled")
            return None

        try:
            logger.info("Running initial context analysis (pre-interview)...")

            # Call LLM for initial analysis
            analysis = self.llm_client.analyze_initial_context(context)

            if analysis:
                # Add metadata
                analysis['timestamp'] = time.time()
                analysis['analysis_type'] = 'initial_context'

                logger.info("Initial context analysis completed successfully")
                return analysis
            else:
                logger.warning("LLM returned no initial analysis")
                return None

        except Exception as e:
            logger.error(f"Initial context analysis error: {e}", exc_info=True)
            return None

    def process(self, transcription: Dict) -> None:
        """
        Process new transcription and trigger analysis if needed.

        Args:
            transcription: Transcription dict with text, speaker, timestamp
        """
        if not self.enabled:
            return

        # Delegate to orchestrator in advanced mode
        if self.mode == "advanced" and self._orchestrator:
            self._orchestrator.process(transcription)
            return

        # Standard mode processing
        try:
            # Add to context
            self.context.add_utterance(transcription)

            # Check if we should trigger analysis
            if self._should_trigger_analysis(transcription):
                # Submit analysis task to thread pool (async)
                self.executor.submit(self._run_analysis)

        except Exception as e:
            logger.error(f"Error processing transcription for analysis: {e}", exc_info=True)

    def analyze_now(self) -> bool:
        """
        Trigger immediate LLM analysis on demand.

        Bypasses the normal trigger logic and rate limiting to run analysis
        immediately with the current conversation context.

        In advanced mode, this triggers only the Question Suggester agent.

        Returns:
            True if analysis was triggered, False if not possible (disabled or no context)
        """
        if not self.enabled:
            logger.warning("Cannot analyze now: LLM analysis is disabled")
            return False

        # Delegate to orchestrator in advanced mode
        if self.mode == "advanced" and self._orchestrator:
            return self._orchestrator.analyze_now()

        # Standard mode
        if self.context.get_utterance_count() == 0:
            logger.warning("Cannot analyze now: no conversation context available")
            return False

        logger.info("Triggering immediate analysis (analyze_now)")

        # Submit analysis task to thread pool (async), with manual_trigger=True
        self.executor.submit(self._run_analysis, True)

        return True

    def _should_trigger_analysis(self, transcription: Dict) -> bool:
        """
        Determine if analysis should be triggered.

        Triggers analysis based on:
        - 6+ utterances since last analysis OR 20+ seconds since last analysis
        - Respects rate limiting (minimum time between requests)

        Args:
            transcription: Current transcription dict

        Returns:
            True if analysis should run
        """
        with self.lock:
            current_time = time.time()

            # Minimum utterances check (for first analysis only)
            if self.context.get_utterance_count() < self.config.min_utterances_before_analysis:
                return False

            # Rate limiting - minimum time between requests
            if current_time - self.last_request_time < self.config.min_seconds_between_requests:
                logger.debug("Rate limited: too soon since last request")
                return False

            # Trigger based on utterance count
            utterances_since_analysis = self.context.get_utterances_since_last_analysis()
            if utterances_since_analysis >= self.config.utterances_between_analysis:
                logger.info(f"Trigger: {utterances_since_analysis} new utterances since last analysis")
                self.last_request_time = current_time
                return True

            # Trigger based on time elapsed
            time_since_analysis = current_time - self.last_analysis_time
            if time_since_analysis >= self.config.max_seconds_between_analysis:
                logger.info(f"Trigger: {time_since_analysis:.1f}s since last analysis")
                self.last_request_time = current_time
                return True

            return False

    def _run_analysis(self, manual_trigger: bool = False) -> None:
        """
        Run LLM analysis (executed in background thread).

        Args:
            manual_trigger: If True, this was triggered by analyze_now command
                           and should send a system message if no insights
        """
        try:
            start_time = time.time()

            # Get formatted context
            conversation = self.context.format_for_llm()

            if not conversation:
                logger.warning("No conversation context to analyze")
                return

            logger.info(f"Running LLM analysis ({self.context.get_utterance_count()} utterances in context)")

            # Call LLM
            analysis = self.llm_client.analyze_conversation(conversation)

            if analysis:
                # Add metadata
                analysis['timestamp'] = time.time()
                analysis['processing_time'] = time.time() - start_time
                analysis['utterance_count'] = self.context.get_utterance_count()
                analysis['speaker_distribution'] = self.context.get_speaker_distribution()

                # Update cumulative signals in context
                self.context.update_cumulative_signals(analysis)

                # Reset utterance counter for next trigger
                self.context.reset_utterances_since_last_analysis()

                # Send to callback
                if self.analysis_callback:
                    self.analysis_callback(analysis)

                # Update last analysis time
                with self.lock:
                    self.last_analysis_time = time.time()

                logger.info(f"Analysis completed successfully in {analysis['processing_time']:.2f}s")
            else:
                logger.info("LLM returned empty response (no new insights)")

                # If manually triggered, notify the client via system message
                if manual_trigger and self.analysis_callback:
                    self.analysis_callback({
                        'type': 'system_message',
                        'message': 'No new insights.',
                        'timestamp': time.time()
                    })

                # Reset counter even for empty responses to avoid getting stuck
                self.context.reset_utterances_since_last_analysis()

                # Update last analysis time
                with self.lock:
                    self.last_analysis_time = time.time()

        except Exception as e:
            logger.error(f"LLM analysis error: {e}", exc_info=True)
            # Show error message in console if callback available
            if self.analysis_callback:
                error_analysis = {
                    'error': str(e),
                    'timestamp': time.time(),
                    'topics': [],
                    'current_theme': "Analysis unavailable",
                    'signals': {'positive': [], 'negative': [], 'inconsistencies': []},
                    'suggested_questions': []
                }
                self.analysis_callback(error_analysis)

    def get_speaker_label(self, speaker_id: Optional[int]) -> str:
        """
        Get human-readable speaker label for a speaker ID.

        Uses the speaker separation results from the agent context.

        Args:
            speaker_id: Speaker ID from transcription

        Returns:
            Human-readable label (e.g., "Interviewer", "Candidate", "Unknown")
        """
        if not self.enabled:
            return "Unknown"

        # In advanced mode, use the orchestrator's context
        if self.mode == "advanced" and self._orchestrator:
            return self._orchestrator.context._get_speaker_label(speaker_id)

        # Standard mode doesn't have speaker separation
        if speaker_id is not None:
            return f"Speaker {speaker_id}"
        return "Unknown"

    def get_final_summary(self) -> Dict:
        """
        Get final summary of the entire interview.

        Returns:
            Dict with cumulative interview assessment
        """
        if not self.enabled:
            return {}

        # Delegate to orchestrator in advanced mode
        if self.mode == "advanced" and self._orchestrator:
            return self._orchestrator.get_final_summary()

        return self.context.get_cumulative_summary()

    def stop(self) -> None:
        """Shutdown the analyzer and thread pool."""
        if not self.enabled:
            return

        logger.info("Shutting down LLM analyzer...")

        # Shutdown based on mode
        if self.mode == "advanced" and self._orchestrator:
            self._orchestrator.stop()
        else:
            # Standard mode: shutdown thread pool
            self.executor.shutdown(wait=True, cancel_futures=False)

        # Log final summary
        summary = self.get_final_summary()
        logger.info(f"Interview summary: {len(summary.get('topics', []))} topics covered, "
                   f"{len(summary.get('positive_signals', []))} positive signals, "
                   f"{len(summary.get('negative_signals', []))} red flags")

        # Log final costs
        if hasattr(self, 'llm_client'):
            cost_summary = self.llm_client.get_cost_summary()
            logger.info(
                f"LLM usage summary: {cost_summary['input_tokens']} input tokens, "
                f"{cost_summary['output_tokens']} output tokens, "
                f"total cost: ${cost_summary['total_cost']:.4f}"
            )

        logger.info("LLM analyzer stopped")

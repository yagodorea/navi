"""Agent Orchestrator for multi-agent analysis system."""
import time
import threading
from typing import Dict, Optional, Callable, List, Any
from concurrent.futures import ThreadPoolExecutor, Future

from .agent_context import AgentContext
from .result_aggregator import ResultAggregator
from .agents.base_agent import BaseAgent
from .agents.speaker_separation_agent import SpeakerSeparationAgent
from .agents.topic_analyzer_agent import TopicAnalyzerAgent
from .agents.signal_detector_agent import SignalDetectorAgent
from .agents.inconsistency_detector_agent import InconsistencyDetectorAgent
from .agents.question_suggester_agent import QuestionSuggesterAgent
from .agents.summarizer_agent import SummarizerAgent
from .gemini_client import GeminiClient
from ..config import LLMAnalysisConfig, AdvancedAnalysisConfig
from ..utils.logger import get_logger

logger = get_logger(__name__)


class AgentOrchestrator:
    """
    Coordinates multiple specialized agents for interview analysis.

    Manages agent lifecycle, cadence-based triggering, and parallel execution.
    Speaker separation runs first, then other agents run in parallel based on
    their individual cadences.
    """

    def __init__(
        self,
        llm_client: GeminiClient,
        config: LLMAnalysisConfig,
        analysis_callback: Optional[Callable[[Dict], None]] = None,
        initial_context: Optional[str] = None
    ):
        """
        Initialize agent orchestrator.

        Args:
            llm_client: Shared Gemini client for all agents
            config: LLM analysis configuration
            analysis_callback: Callback for sending analysis results
            initial_context: Optional initial interview context
        """
        self.llm_client = llm_client
        self.config = config
        self.advanced_config = config.advanced
        self.analysis_callback = analysis_callback

        # Shared context for all agents
        self.context = AgentContext(initial_context=initial_context)

        # Result aggregator
        self.aggregator = ResultAggregator()

        # Initialize agents
        self._init_agents()

        # Thread pool for parallel agent execution
        self.executor = ThreadPoolExecutor(
            max_workers=self.advanced_config.max_concurrent_agents,
            thread_name_prefix="agent_orchestrator"
        )

        # Lock for thread safety
        self.lock = threading.Lock()

        # Tracking state
        self.last_analysis_time = time.time()
        self.last_aggregation_time = time.time()
        self._running = True

        # Minimum time between aggregated outputs (avoid spamming)
        self.min_aggregation_interval = 5.0

        logger.info(
            f"Agent orchestrator initialized with {len(self.agents)} agents"
        )

    def _init_agents(self) -> None:
        """Initialize all agents based on configuration."""
        self.agents: List[BaseAgent] = []

        # Speaker separation always runs first (needs context reference for readiness check)
        self.speaker_agent = SpeakerSeparationAgent(
            llm_client=self.llm_client,
            cadence_seconds=30.0,
            context=self.context
        )
        self.agents.append(self.speaker_agent)

        # Initialize parallel agents based on configuration
        self._topic_agent: Optional[TopicAnalyzerAgent] = None
        self._signal_agent: Optional[SignalDetectorAgent] = None
        self._inconsistency_agent: Optional[InconsistencyDetectorAgent] = None
        self._question_agent: Optional[QuestionSuggesterAgent] = None

        cfg = self.advanced_config

        # Topic Analyzer
        if cfg.topic_analyzer:
            self._topic_agent = TopicAnalyzerAgent(
                llm_client=self.llm_client,
                cadence_seconds=cfg.topic_analyzer_cadence_seconds,
                context_size=cfg.topic_analyzer_context_size
            )
            self.agents.append(self._topic_agent)
            logger.info(f"Topic analyzer enabled (cadence: {cfg.topic_analyzer_cadence_seconds}s, context: {cfg.topic_analyzer_context_size})")

        # Signal Detector
        if cfg.signal_detector:
            self._signal_agent = SignalDetectorAgent(
                llm_client=self.llm_client,
                cadence_seconds=cfg.signal_detector_cadence_seconds,
                context_size=cfg.signal_detector_context_size
            )
            self.agents.append(self._signal_agent)
            logger.info(f"Signal detector enabled (cadence: {cfg.signal_detector_cadence_seconds}s, context: {cfg.signal_detector_context_size})")

        # Inconsistency Detector
        if cfg.inconsistency_detector:
            self._inconsistency_agent = InconsistencyDetectorAgent(
                llm_client=self.llm_client,
                cadence_seconds=cfg.inconsistency_detector_cadence_seconds,
                context_size=cfg.inconsistency_detector_context_size
            )
            self.agents.append(self._inconsistency_agent)
            logger.info(f"Inconsistency detector enabled (cadence: {cfg.inconsistency_detector_cadence_seconds}s, context: {cfg.inconsistency_detector_context_size})")

        # Question Suggester
        if cfg.question_suggester:
            self._question_agent = QuestionSuggesterAgent(
                llm_client=self.llm_client,
                cadence_seconds=cfg.question_suggester_cadence_seconds,
                context_size=cfg.question_suggester_context_size
            )
            self.agents.append(self._question_agent)
            logger.info(f"Question suggester enabled (cadence: {cfg.question_suggester_cadence_seconds}s, context: {cfg.question_suggester_context_size})")

        # Summarizer (runs on demand only, not part of regular cycle)
        self._summarizer_agent = SummarizerAgent(llm_client=self.llm_client)
        logger.info("Summarizer agent initialized (on-demand only)")

    def register_agent(self, agent: BaseAgent) -> None:
        """
        Register an additional agent.

        Args:
            agent: Agent to register
        """
        self.agents.append(agent)
        logger.info(f"Registered agent: {agent.name}")

    def process(self, transcription: Dict) -> None:
        """
        Process new transcription and trigger agents as needed.

        Args:
            transcription: Transcription dict with text, speaker, timestamp
        """
        if not self._running:
            return

        try:
            # Add utterance to shared context
            self.context.add_utterance(transcription)

            # Check if we should run agents
            if self._should_run_analysis():
                self.executor.submit(self._run_analysis_cycle)

        except Exception as e:
            logger.error(f"Error processing transcription: {e}", exc_info=True)

    def _should_run_analysis(self) -> bool:
        """
        Determine if analysis cycle should run.

        Returns:
            True if should run
        """
        # Don't run any analysis until at least 2 speakers have been detected
        if not self.speaker_agent.ready:
            return False

        # Need minimum utterances
        if self.context.get_utterance_count() < 4:
            return False

        # Check if any agent is ready to run
        for agent in self.agents:
            if agent.should_run():
                return True

        return False

    def _run_analysis_cycle(self) -> None:
        """Run a complete analysis cycle with all ready agents."""
        try:
            # Phase 1: Run speaker separation first (if needed)
            if not self.speaker_agent.is_identification_done:
                if self.speaker_agent.should_run():
                    result = self.speaker_agent.run(self.context)
                    if result:
                        logger.info("Speaker identification completed")

            # Phase 2: Run parallel agents (those that are ready)
            futures: List[Future] = []
            ready_agents = [
                agent for agent in self.agents
                if agent != self.speaker_agent and agent.should_run()
            ]

            for agent in ready_agents:
                future = self.executor.submit(self._run_single_agent, agent)
                futures.append(future)

            # Wait for all agents to complete
            for future in futures:
                try:
                    future.result(timeout=30.0)  # 30 second timeout per agent
                except Exception as e:
                    logger.error(f"Agent execution error: {e}")

            # Phase 3: Aggregate and send results
            self._send_aggregated_results()

            # Update last analysis time
            with self.lock:
                self.last_analysis_time = time.time()

        except Exception as e:
            logger.error(f"Analysis cycle error: {e}", exc_info=True)

    def _run_single_agent(self, agent: BaseAgent) -> Optional[Dict[str, Any]]:
        """
        Run a single agent and update aggregator.

        Args:
            agent: Agent to run

        Returns:
            Agent result or None
        """
        try:
            result = agent.run(self.context)

            if result:
                # Update aggregator based on agent type
                with self.lock:
                    if hasattr(agent, 'name'):
                        if agent.name == "topic_analyzer":
                            self.aggregator.update_topic_analysis(result)
                            self.context.update_from_topic_analysis(result)
                        elif agent.name == "signal_detector":
                            self.aggregator.update_signal_detection(result)
                            self.context.update_from_signal_detection(result)
                        elif agent.name == "inconsistency_detector":
                            self.aggregator.update_inconsistency_detection(result)
                            self.context.update_from_inconsistency_detection(result)
                        elif agent.name == "question_suggester":
                            self.aggregator.update_question_suggestion(result)
                            self.context.update_from_question_suggestion(result)

                logger.debug(f"Agent {agent.name} completed with result")

            return result

        except Exception as e:
            logger.error(f"Error running agent {agent.name}: {e}", exc_info=True)
            return None

    def _send_aggregated_results(self) -> None:
        """Aggregate results from all agents and send to callback."""
        current_time = time.time()

        # Throttle aggregated output
        if current_time - self.last_aggregation_time < self.min_aggregation_interval:
            return

        with self.lock:
            aggregated = self.aggregator.aggregate_and_clear()

        if aggregated and self.analysis_callback:
            self.analysis_callback(aggregated)
            self.last_aggregation_time = current_time
            logger.info("Sent aggregated analysis results")

    def analyze_now(self) -> bool:
        """
        Trigger immediate analysis (question suggester only in advanced mode).

        Returns:
            True if analysis was triggered
        """
        if self.context.get_utterance_count() == 0:
            logger.warning("Cannot analyze now: no conversation context")
            return False

        # Don't analyze until at least 2 speakers have been detected
        if not self.speaker_agent.ready:
            logger.warning("Cannot analyze now: waiting for second speaker to join")
            return False

        logger.info("Triggering immediate analysis (question suggester)")

        # In advanced mode, analyze_now only triggers the question suggester
        if self._question_agent:
            self.executor.submit(self._run_question_suggester_now)
            return True
        else:
            # Fallback: run full analysis cycle
            self.executor.submit(self._run_analysis_cycle)
            return True

    def _run_question_suggester_now(self) -> None:
        """Run question suggester immediately and send result."""
        try:
            if self._question_agent:
                result = self._question_agent.run(self.context)
                if result and self.analysis_callback:
                    # Send just the question suggester result
                    self.analysis_callback({
                        "type": "analysis",
                        "mode": "advanced",
                        "timestamp": time.time(),
                        "suggested_questions": result.get("suggested_questions", []),
                        "triggered_by": "analyze_now"
                    })
                elif self.analysis_callback:
                    # No new questions to suggest
                    self.analysis_callback({
                        "type": "system_message",
                        "message": "No new questions to suggest at this time.",
                        "timestamp": time.time()
                    })

        except Exception as e:
            logger.error(f"Error in analyze_now: {e}", exc_info=True)
            if self.analysis_callback:
                self.analysis_callback({
                    "type": "system_message",
                    "message": "Analysis failed.",
                    "timestamp": time.time()
                })

    def get_final_summary(self, use_llm: bool = True) -> Dict:
        """
        Get final summary of the interview.

        Args:
            use_llm: If True, use summarizer agent for LLM-generated summary.
                     If False, return basic cumulative data only.

        Returns:
            Summary dict with cumulative data (and LLM assessment if use_llm=True)
        """
        # Get basic summary from context
        basic_summary = self.context.get_summary()

        # Try to get LLM-generated summary if requested
        if use_llm and self._summarizer_agent:
            try:
                llm_summary = self._summarizer_agent.generate_summary(self.context)
                if llm_summary:
                    # Merge LLM summary with basic summary
                    basic_summary["llm_summary"] = llm_summary
            except Exception as e:
                logger.error(f"Failed to generate LLM summary: {e}")

        return basic_summary

    def stop(self) -> None:
        """Stop the orchestrator and clean up."""
        logger.info("Stopping agent orchestrator...")
        self._running = False

        # Shutdown thread pool
        self.executor.shutdown(wait=True, cancel_futures=False)

        # Log final summary
        summary = self.get_final_summary()
        logger.info(
            f"Agent orchestrator stopped. Summary: "
            f"{len(summary.get('topics', []))} topics, "
            f"{len(summary.get('positive_signals', []))} positive signals, "
            f"{len(summary.get('negative_signals', []))} red flags"
        )

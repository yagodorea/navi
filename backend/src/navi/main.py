"""Main application entry point for Navi."""
import argparse
import os
import select
import signal
import sys
import termios
import time
import tty
from pathlib import Path
from threading import Thread
from typing import Optional, TYPE_CHECKING
import numpy as np

from .config import Config
from .utils.logger import setup_logger

# Monolith mode imports (require sounddevice, not available in Docker)
# These are imported lazily in main() to avoid import errors in service mode
if TYPE_CHECKING:
    from .audio.audio_manager import AudioManager
    from .transcription.engine_factory import create_transcription_engine
    from .outputs.output_manager import OutputManager
    from .analysis.llm_analyzer import LLMAnalyzer
    from .outputs.analysis_console import AnalysisConsoleOutput
    from .outputs.analysis_log import AnalysisLogOutput
    from .outputs.initial_analysis_display import InitialAnalysisDisplay


class Navi:
    """Main application orchestrator."""

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize Navi application.

        Args:
            config_path: Path to configuration file
        """
        # Load configuration
        self.config = Config.load(config_path)

        # Setup logging
        self.logger = setup_logger("navi", self.config.app.log_level, self.config.app.log_file_path)
        self.logger.info("=" * 60)
        self.logger.info("Navi - Interview Copilot")
        self.logger.info("=" * 60)

        # Initialize components
        self.output_manager = OutputManager(self.config)

        # Initialize LLM analysis (if enabled)
        self.analysis_console = AnalysisConsoleOutput(self.config.analysis)
        self.analysis_log = AnalysisLogOutput(self.config.analysis)
        self.llm_analyzer = LLMAnalyzer(
            config=self.config.analysis,
            analysis_callback=self._handle_analysis
        )

        # Audio manager for single aggregate device (auto-detects device)
        self.audio_manager = AudioManager(
            config=self.config,
            audio_callback=self._handle_audio
        )

        # Update transcription config with detected sample rate
        self.config.transcription.sample_rate = self.audio_manager.get_sample_rate()
        self.logger.info(f"Using detected sample rate: {self.config.transcription.sample_rate} Hz")

        # Streaming transcription engine (Deepgram or On-device)
        self.transcription_engine = create_transcription_engine(
            config=self.config.transcription,
            output_callback=self._handle_transcription
        )

        # Pre-load on-device models (so they're ready when interview starts)
        self.transcription_engine.preload()

        # Signal handlers
        self._running = True
        self._keyboard_thread: Optional[Thread] = None
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _handle_audio(self, audio_chunk: np.ndarray, source_id: str) -> None:
        """
        Handle incoming audio chunks from audio manager.

        Args:
            audio_chunk: Audio data
            source_id: Source identifier (always "audio" for aggregate device)
        """
        # Streaming API: send audio chunks immediately to Deepgram
        self.transcription_engine.transcribe(audio_chunk, source_id)

    def _handle_transcription(self, transcription: dict) -> None:
        """
        Handle transcription results and send to output.

        Args:
            transcription: Transcription result dictionary
        """
        # Send to output handlers
        self.output_manager.write_all(transcription)

        # Send to LLM analyzer (non-blocking)
        if self.config.analysis.enabled:
            self.llm_analyzer.process(transcription)

    def _handle_analysis(self, analysis: dict) -> None:
        """
        Handle LLM analysis results.

        Args:
            analysis: Analysis result dictionary
        """
        # Display in console
        self.analysis_console.display_analysis(analysis)

        # Log to file
        self.analysis_log.write(analysis)

    def _signal_handler(self, _signum, _frame) -> None:
        """
        Handle shutdown signals (Ctrl+C, SIGTERM).

        Args:
            _signum: Signal number (unused)
            _frame: Current stack frame (unused)
        """
        self.logger.info("\nShutdown signal received")
        self._running = False
        sys.exit()

    def _keyboard_listener(self) -> None:
        """
        Listen for keyboard input in a background thread.
        Handles Space key to toggle pause/resume.
        """
        # Save original terminal settings
        if not sys.stdin.isatty():
            self.logger.warning("stdin is not a terminal, keyboard shortcuts disabled")
            return

        old_settings = termios.tcgetattr(sys.stdin)

        try:
            # Set terminal to raw mode (no buffering, no echo)
            tty.setraw(sys.stdin.fileno())

            while self._running:
                # Check if input is available (non-blocking with timeout)
                if select.select([sys.stdin], [], [], 0.1)[0]:
                    char = sys.stdin.read(1)

                    # Space key toggles pause
                    if char == ' ':
                        is_paused = self.audio_manager.toggle_pause()
                        if is_paused:
                            print("\r\n" + "=" * 40 + "\r\n")
                            print("  RECORDING PAUSED - Press Space to resume\r\n")
                            print("=" * 40 + "\r\n")
                        else:
                            print("\r\n" + "=" * 40 + "\r\n")
                            print("  RECORDING RESUMED\r\n")
                            print("=" * 40 + "\r\n")

                    # Ctrl+C (ASCII 3) triggers shutdown
                    elif char == '\x03':
                        self.logger.info("\nCtrl+C detected")
                        self._running = False
                        break

        except Exception as e:
            self.logger.error(f"Keyboard listener error: {e}")
        finally:
            # Restore terminal settings
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)

    def _list_context_files(self) -> list[Path]:
        """
        List all available context files in the context directory.

        Returns:
            List of Path objects for context files
        """
        context_dir = Path(__file__).parent.parent.parent / "context"

        if not context_dir.exists():
            return []

        # Find all text files in context directory
        context_files = sorted(context_dir.glob("*.txt"))
        return context_files

    def _select_context_file(self) -> Optional[Path]:
        """
        Display interactive menu for user to select a context file.

        Returns:
            Selected context file Path or None if skipped/no files
        """
        context_files = self._list_context_files()

        if not context_files:
            self.logger.warning("No context files found in 'context/' directory")
            self.logger.info("Create a .txt file in the 'context/' directory to use initial context")
            return None

        # Display menu
        print("\n" + "=" * 60)
        print("SELECT INTERVIEW CONTEXT")
        print("=" * 60)
        print("\nAvailable context files:")

        for i, file in enumerate(context_files, 1):
            print(f"  {i}. {file.name}")

        print(f"  0. Skip initial context (proceed directly to interview)")
        print()

        # Get user selection
        while True:
            try:
                choice = input("Select a file (enter number): ").strip()

                if not choice:
                    continue

                choice_num = int(choice)

                if choice_num == 0:
                    self.logger.info("Skipping initial context analysis")
                    return None

                if 1 <= choice_num <= len(context_files):
                    selected = context_files[choice_num - 1]
                    self.logger.info(f"Selected: {selected.name}")
                    return selected
                else:
                    print(f"Invalid selection. Please enter a number between 0 and {len(context_files)}")

            except ValueError:
                print("Invalid input. Please enter a number.")
            except KeyboardInterrupt:
                self.logger.info("\nSelection cancelled - shutting down")
                self._running = False
                return None

    def _run_initial_context_analysis(self) -> bool:
        """
        Run initial context analysis (pre-interview phase).

        Returns:
            True if analysis completed successfully, False otherwise
        """
        # Check if initial context is required
        if not self.config.analysis.enabled:
            self.logger.info("LLM analysis disabled, skipping initial context")
            return True

        if not self.config.analysis.require_initial_context:
            self.logger.info("Initial context not required, proceeding to interview")
            return True

        # Let user select context file
        context_file = self._select_context_file()

        # Check if shutdown was requested during selection
        if not self._running:
            return False

        if not context_file:
            self.logger.info("No context file selected, proceeding without initial analysis")
            return True

        # Read context from selected file
        try:
            with open(context_file, 'r', encoding='utf-8') as f:
                context = f.read()

            self.logger.info("")
            self.logger.info("=" * 60)
            self.logger.info("RUNNING PRE-INTERVIEW ANALYSIS")
            self.logger.info("=" * 60)
            self.logger.info("")

            # Run initial analysis
            analysis = self.llm_analyzer.analyze_initial_context(context)

            # Check if shutdown was requested during analysis
            if not self._running:
                return False

            if analysis:
                # Display initial analysis
                display = InitialAnalysisDisplay()
                display.display(analysis)

                # Save to analysis log
                self.analysis_log.write(analysis)

                # Wait for user to press Enter
                try:
                    input()  # Wait for Enter key
                except KeyboardInterrupt:
                    self.logger.info("\nShutdown requested")
                    self._running = False
                    return False

                # Check if shutdown was requested
                if not self._running:
                    return False

                self.logger.info("Starting interview phase...")
                return True
            else:
                self.logger.warning("Initial context analysis failed")
                self.logger.info("Proceeding to interview without initial analysis")
                return True

        except KeyboardInterrupt:
            self.logger.info("\nShutdown requested during initial analysis")
            self._running = False
            return False
        except Exception as e:
            self.logger.error(f"Error during initial context analysis: {e}", exc_info=True)
            self.logger.info("Proceeding to interview without initial analysis")
            return True

    def start(self) -> None:
        """Start the application (two-phase: pre-interview + interview)."""
        self.logger.info("Starting Navi...")

        try:
            # Open output files
            self.output_manager.open_all()
            self.analysis_log.open()

            # Phase 1: Pre-interview analysis
            if not self._run_initial_context_analysis():
                # Either failed or shutdown was requested
                if not self._running:
                    self.logger.info("Shutdown requested before interview started")
                else:
                    self.logger.error("Failed to complete initial context analysis")
                return

            # Phase 2: Start interview transcription
            self.logger.info("")
            self.logger.info("=" * 60)
            self.logger.info("STARTING LIVE INTERVIEW TRANSCRIPTION")
            self.logger.info("=" * 60)
            self.logger.info("")

            # Start transcription and audio components
            self.transcription_engine.start()
            self.audio_manager.start_all()

            self.logger.info("")
            self.logger.info("=" * 60)
            self.logger.info("Navi is running.")
            self.logger.info("  Press SPACE to pause/resume recording")
            self.logger.info("  Press Ctrl+C to stop")
            self.logger.info("=" * 60)
            self.logger.info("")

            # Start keyboard listener in background thread
            self._keyboard_thread = Thread(target=self._keyboard_listener, daemon=True)
            self._keyboard_thread.start()

            # Wait for shutdown signal
            while self._running:
                time.sleep(0.1)

        except Exception as e:
            self.logger.error(f"Error during execution: {e}", exc_info=True)
        finally:
            self.stop()

    def stop(self) -> None:
        """Stop the application gracefully."""
        self.logger.info("")
        self.logger.info("=" * 60)
        self.logger.info("Shutting down Navi...")
        self.logger.info("=" * 60)

        # Stop components in reverse order
        self.audio_manager.stop_all()
        time.sleep(0.5)  # Allow buffers to drain

        self.transcription_engine.stop()

        # Stop LLM analyzer and save final summary
        if self.config.analysis.enabled:
            summary = self.llm_analyzer.get_final_summary()
            self.llm_analyzer.stop()

            # Save final summary to file
            if summary:
                self._save_final_summary(summary)

        self.analysis_log.close()
        self.output_manager.close_all()

        self.logger.info("Navi stopped successfully")
        self.logger.info("=" * 60)

    def _save_final_summary(self, summary: dict) -> None:
        """Save final interview summary to file."""
        import json
        from datetime import datetime

        try:
            # Create output directory if needed
            output_dir = Path("output/summaries")
            output_dir.mkdir(parents=True, exist_ok=True)

            # Generate filename with timestamp
            timestamp_str = datetime.now().strftime('%Y%m%d_%H%M%S')
            summary_file = output_dir / f"interview_summary_{timestamp_str}.json"

            # Save summary
            with open(summary_file, 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)

            self.logger.info(f"Final interview summary saved to: {summary_file}")

            # Print summary to console
            print("\n" + "=" * 60)
            print("FINAL INTERVIEW SUMMARY")
            print("=" * 60)
            print(f"\nTopics Covered ({len(summary.get('topics', []))}):")
            for topic in summary.get('topics', []):
                print(f"  • {topic}")

            print(f"\nPositive Signals ({len(summary.get('positive_signals', []))}):")
            for signal in summary.get('positive_signals', [])[:10]:  # Show first 10
                print(f"  ✓ {signal}")
            if len(summary.get('positive_signals', [])) > 10:
                print(f"  ... and {len(summary.get('positive_signals', [])) - 10} more")

            print(f"\nRed Flags ({len(summary.get('negative_signals', []))}):")
            for signal in summary.get('negative_signals', []):
                print(f"  ⚠ {signal}")

            if summary.get('inconsistencies'):
                print(f"\nInconsistencies ({len(summary.get('inconsistencies', []))}):")
                for inconsistency in summary.get('inconsistencies', []):
                    print(f"  ⚡ {inconsistency}")

            print(f"\nTotal Utterances: {summary.get('total_utterances', 0)}")
            print("=" * 60)
            print()

        except Exception as e:
            self.logger.error(f"Failed to save final summary: {e}", exc_info=True)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Navi - Interview Copilot"
    )
    parser.add_argument(
        '--config',
        help='Path to configuration file (default: config/default_config.yaml)',
        default=None
    )
    parser.add_argument(
        '--mode',
        choices=['monolith', 'service'],
        default='monolith',
        help='Run mode: monolith (CLI) or service (FastAPI server)'
    )
    parser.add_argument(
        '--host',
        default='0.0.0.0',
        help='Host to bind service mode (default: 0.0.0.0)'
    )
    parser.add_argument(
        '--port',
        type=int,
        default=8000,
        help='Port for service mode (default: 8000)'
    )
    args = parser.parse_args()

    if args.mode == 'monolith':
        # Original CLI mode - import monolith dependencies here
        # (these require sounddevice which isn't available in Docker)
        from .audio.audio_manager import AudioManager
        from .transcription.engine_factory import create_transcription_engine
        from .outputs.output_manager import OutputManager
        from .analysis.llm_analyzer import LLMAnalyzer
        from .outputs.analysis_console import AnalysisConsoleOutput
        from .outputs.analysis_log import AnalysisLogOutput
        from .outputs.initial_analysis_display import InitialAnalysisDisplay

        app = Navi(config_path=args.config)
        app.start()
    else:
        # Service mode (FastAPI server)
        import uvicorn
        from .config import Config
        from .service.app import create_app
        from .utils.logger import setup_logger

        config = Config.load(args.config)

        # Setup logging for service mode
        setup_logger("navi", config.app.log_level, config.app.log_file_path)

        fastapi_app = create_app(config)

        print("=" * 69)
        print("""
░▒▓███████▓▒░ ░▒▓██████▓▒░░▒▓█▓▒░░▒▓█▓▒░▒▓█▓▒░ ✨🧚‍♀️✨
░▒▓█▓▒░░▒▓█▓▒░▒▓█▓▒░░▒▓█▓▒░▒▓█▓▒░░▒▓█▓▒░▒▓█▓▒░ 
░▒▓█▓▒░░▒▓█▓▒░▒▓█▓▒░░▒▓█▓▒░░▒▓█▓▒▒▓█▓▒░░▒▓█▓▒░ 
░▒▓█▓▒░░▒▓█▓▒░▒▓████████▓▒░░▒▓█▓▒▒▓█▓▒░░▒▓█▓▒░ 
░▒▓█▓▒░░▒▓█▓▒░▒▓█▓▒░░▒▓█▓▒░ ░▒▓█▓▓█▓▒░ ░▒▓█▓▒░ 
░▒▓█▓▒░░▒▓█▓▒░▒▓█▓▒░░▒▓█▓▒░ ░▒▓█▓▓█▓▒░ ░▒▓█▓▒░ 
░▒▓█▓▒░░▒▓█▓▒░▒▓█▓▒░░▒▓█▓▒░  ░▒▓██▓▒░  ░▒▓█▓▒░ ╔═╗┌─┐┬─┐┬  ┬┬┌─┐┌─┐  ╔╦╗┌─┐┌┬┐┌─┐
                                               ╚═╗├┤ ├┬┘└┐┌┘││  ├┤   ║║║│ │ ││├┤
                                               ╚═╝└─┘┴└─ └┘ ┴└─┘└─┘  ╩ ╩└─┘─┴┘└─┘
                                  """)
        print("=" * 69)
        print(f"Starting server on {args.host}:{args.port}")
        print("API docs: http://{}:{}/docs".format(
            'localhost' if args.host == '0.0.0.0' else args.host,
            args.port
        ))
        print("=" * 69)

        uvicorn.run(fastapi_app, host=args.host, port=args.port)


if __name__ == '__main__':
    main()

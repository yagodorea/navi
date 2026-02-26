"""Console output handler for LLM analysis results."""
from typing import Dict, List
from colorama import Fore, Style, init
from ..config import LLMAnalysisConfig
from ..utils.logger import get_logger

logger = get_logger(__name__)

# Initialize colorama
init(autoreset=True)


class AnalysisConsoleOutput:
    """Formatted console output for LLM analysis."""

    def __init__(self, config: LLMAnalysisConfig):
        """
        Initialize analysis console output handler.

        Args:
            config: LLM analysis configuration
        """
        self.enabled = config.show_in_console
        self.color = getattr(Fore, config.console_color.upper(), Fore.MAGENTA)

        if self.enabled:
            logger.info("Analysis console output enabled")

    def display_analysis(self, analysis: Dict) -> None:
        """
        Display analysis in formatted console output.

        Args:
            analysis: Analysis dict from LLM
        """
        if not self.enabled:
            return

        # Handle error case
        if 'error' in analysis:
            self._display_error(analysis)
            return

        width = 60

        # Top border
        print(f"\n{self.color}┌─ ANALYSIS {'─' * (width - 12)}┐{Style.RESET_ALL}")

        # Topics
        topics = analysis.get('topics', [])
        if topics:
            topics_str = ", ".join(topics[:3])  # Max 3 topics
            self._print_line(f"🎯 TOPICS: {topics_str}", width)
        else:
            self._print_line("🎯 TOPICS: None identified", width)

        self._print_line("", width)  # Empty line

        # Positive signals
        positives = analysis.get('signals', {}).get('positive', [])
        if positives:
            self._print_line("✅ POSITIVE SIGNALS:", width)
            for signal in positives[:3]:  # Max 3
                self._print_wrapped(f"• {signal}", width, indent=3)
            self._print_line("", width)

        # Negative signals and inconsistencies
        negatives = analysis.get('signals', {}).get('negative', [])
        inconsistencies = analysis.get('signals', {}).get('inconsistencies', [])
        all_negatives = negatives + inconsistencies

        if all_negatives:
            self._print_line("⚠️  NEGATIVE SIGNALS:", width)
            for signal in all_negatives[:3]:  # Max 3
                self._print_wrapped(f"• {signal}", width, indent=3)
            self._print_line("", width)
        else:
            self._print_line("⚠️  NEGATIVE SIGNALS: None", width)
            self._print_line("", width)

        # Suggested questions
        questions = analysis.get('suggested_questions', [])
        if questions:
            self._print_line("💡 SUGGESTED QUESTIONS:", width)
            for i, question in enumerate(questions[:2], 1):  # Max 2
                self._print_wrapped(f"{i}. {question}", width, indent=3)
        else:
            self._print_line("💡 SUGGESTED QUESTIONS: None", width)

        # Bottom border
        print(f"{self.color}└{'─' * (width - 2)}┘{Style.RESET_ALL}\n")

    def _display_error(self, analysis: Dict) -> None:
        """Display error message."""
        width = 60
        print(f"\n{self.color}┌─ ANALYSIS ERROR {'─' * (width - 18)}┐{Style.RESET_ALL}")
        self._print_line(f"❌ {analysis.get('error', 'Unknown error')}", width)
        print(f"{self.color}└{'─' * (width - 2)}┘{Style.RESET_ALL}\n")

    def _print_line(self, text: str, width: int) -> None:
        """Print a single line with border."""
        padding = width - len(text) - 4
        if padding < 0:
            text = text[:width-7] + "..."
            padding = 0
        print(f"{self.color}│ {text}{' ' * padding} │{Style.RESET_ALL}")

    def _print_wrapped(self, text: str, width: int, indent: int = 0) -> None:
        """Print text with word wrapping."""
        max_width = width - 6 - indent  # Account for borders and indent
        lines = self._wrap_text(text, max_width)

        for line in lines:
            indent_str = " " * indent
            padding = width - len(indent_str) - len(line) - 4
            if padding < 0:
                padding = 0
            print(f"{self.color}│ {indent_str}{line}{' ' * padding} │{Style.RESET_ALL}")

    def _wrap_text(self, text: str, max_width: int) -> List[str]:
        """
        Wrap text to fit within max width.

        Args:
            text: Text to wrap
            max_width: Maximum width per line

        Returns:
            List of wrapped lines
        """
        if len(text) <= max_width:
            return [text]

        words = text.split()
        lines = []
        current_line = []
        current_length = 0

        for word in words:
            if current_length + len(word) + 1 <= max_width:
                current_line.append(word)
                current_length += len(word) + 1
            else:
                if current_line:
                    lines.append(" ".join(current_line))
                current_line = [word]
                current_length = len(word)

        if current_line:
            lines.append(" ".join(current_line))

        return lines

    def close(self) -> None:
        """Close console output (no-op)."""
        pass

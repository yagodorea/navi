"""Console display for initial context analysis (pre-interview)."""
from typing import Dict, List
from colorama import Fore, Style, init
from ..utils.logger import get_logger

logger = get_logger(__name__)

# Initialize colorama
init(autoreset=True)


class InitialAnalysisDisplay:
    """Formatted console display for initial context analysis."""

    def __init__(self):
        """Initialize initial analysis display handler."""
        self.color = Fore.CYAN

    def display(self, analysis: Dict) -> None:
        """
        Display initial context analysis in formatted console output.

        Args:
            analysis: Initial analysis dict from LLM
        """
        width = 80

        # Top border
        print(f"\n{self.color}{'=' * width}{Style.RESET_ALL}")
        print(f"{self.color}{'INITIAL INTERVIEW ANALYSIS':^{width}}{Style.RESET_ALL}")
        print(f"{self.color}{'=' * width}{Style.RESET_ALL}\n")

        # Starter questions
        starter_questions = analysis.get('starter_questions', [])
        if starter_questions:
            print(f"{Fore.GREEN}🎯 STARTER QUESTIONS:{Style.RESET_ALL}")
            for i, q in enumerate(starter_questions, 1):
                question = q.get('question', q) if isinstance(q, dict) else q
                print(f"  {i}. {question}")

                # Show expected answer outline if available
                if isinstance(q, dict) and 'expected_answer' in q:
                    print(f"     {Fore.YELLOW}Expected: {q['expected_answer']}{Style.RESET_ALL}")
            print()

        # Key signals to listen for
        listen_for = analysis.get('listen_for', [])
        if listen_for:
            print(f"{Fore.MAGENTA}👂 KEY SIGNALS TO LISTEN FOR:{Style.RESET_ALL}")
            for signal in listen_for:
                print(f"  • {signal}")
            print()

        # Additional context
        additional_notes = analysis.get('notes', analysis.get('additional_context', ''))
        if additional_notes:
            print(f"{Fore.BLUE}📝 NOTES:{Style.RESET_ALL}")
            print(f"  {additional_notes}")
            print()

        # Bottom border
        print(f"{self.color}{'=' * width}{Style.RESET_ALL}")
        print(f"\n{Fore.WHITE}Press ENTER when ready to start the interview...{Style.RESET_ALL}")

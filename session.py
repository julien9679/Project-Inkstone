"""
InkstoneSession: lightweight session state for Project Inkstone.

Stores the context matrices generated during profile runs so that
follow-up queries can be answered conversationally without re-running
the full data pipeline. Also maintains a compact turn log so the
model has enough thread to follow a conversation without blowing the
E2B context window with full scholarly profiles.
"""

MAX_LOG_TURNS = 6  # 3 user + 3 assistant, enough context without pressure


class InkstoneSession:
    def __init__(self):
        # { char: { lang: context_matrix_str } }
        self.char_contexts: dict = {}
        # Rolling log: [{"role": "user"|"assistant", "text": "..."}]
        self._log: list = []

    # ------------------------------------------------------------------
    # Context matrix storage
    # ------------------------------------------------------------------

    def store_context(self, char: str, lang: str, context: str) -> None:
        """Store the context matrix used to generate a profile this session."""
        self.char_contexts.setdefault(char, {})[lang] = context

    def get_context(self, char: str, lang: str) -> str | None:
        """Return a previously stored context matrix, or None."""
        return self.char_contexts.get(char, {}).get(lang)

    def has_context(self, char: str, lang: str) -> bool:
        return self.get_context(char, lang) is not None

    def get_all_contexts_for_char(self, char: str) -> dict:
        """All lang→context entries stored for a character this session."""
        return dict(self.char_contexts.get(char, {}))

    def profiled_chars(self) -> list:
        return list(self.char_contexts.keys())

    # ------------------------------------------------------------------
    # Turn log
    # ------------------------------------------------------------------

    def add_turn(self, role: str, text: str) -> None:
        """Append a turn; trim to MAX_LOG_TURNS."""
        self._log.append({"role": role, "text": text})
        if len(self._log) > MAX_LOG_TURNS:
            self._log = self._log[-MAX_LOG_TURNS:]

    def format_log(self) -> str:
        """
        Compact string representation of recent turns for prompt injection.
        Only logged if non-empty.
        """
        if not self._log:
            return ""
        lines = ["=== RECENT CONVERSATION ==="]
        for turn in self._log:
            prefix = "User" if turn["role"] == "user" else "Inkstone"
            lines.append(f"  [{prefix}] {turn['text']}")
        return "\n".join(lines)

    def has_history(self) -> bool:
        return bool(self._log)


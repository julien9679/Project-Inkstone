# session.py
"""
Real conversation history for Project Inkstone.

Stores the actual exchange — user messages and assistant responses — as a
proper turn list. CJK characters are collected from user messages as they
appear; this drives which character data gets injected into the model context.

No parsing, no routing metadata, no structured character tracking beyond
the simple ordered list of characters the user has mentioned.
"""
import re

_CJK_RE = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf]')


class ConversationSession:

    def __init__(self, max_turns: int = 6):
        self._history = []   # list of {"role": ..., "content": ...}
        self._chars   = []   # ordered unique CJK chars from user messages
        self.max_turns = max_turns

    def add_user(self, message: str):
        self._history.append({"role": "user", "content": message})
        for ch in _CJK_RE.findall(message):
            if ch not in self._chars:
                self._chars.append(ch)
        self._trim()

    def add_assistant(self, message: str):
        self._history.append({"role": "assistant", "content": message})

    def _trim(self):
        """Remove oldest user+assistant pair when over limit."""
        user_count = sum(1 for t in self._history if t["role"] == "user")
        while user_count > self.max_turns:
            for i, t in enumerate(self._history):
                if t["role"] == "user":
                    self._history.pop(i)
                    if i < len(self._history) and self._history[i]["role"] == "assistant":
                        self._history.pop(i)
                    break
            user_count -= 1

    def get_chars(self) -> list:
        """All unique CJK characters mentioned by the user, in order of first appearance."""
        return list(self._chars)

    def get_history(self, max_assistant_len: int = 400) -> list:
        """
        Conversation history for model injection.
        Long assistant responses are truncated to keep the context manageable.
        """
        result = []
        for turn in self._history:
            if turn["role"] == "assistant" and len(turn["content"]) > max_assistant_len:
                content = turn["content"][:max_assistant_len] + "\n[…]"
            else:
                content = turn["content"]
            result.append({"role": turn["role"], "content": content})
        return result

    @property
    def is_empty(self) -> bool:
        return len(self._history) == 0

    def reset(self):
        self._history.clear()
        self._chars.clear()


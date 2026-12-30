"""The tutor's back end. Self-contained: only adapter.py knows about the app around it. README.md says how to plug it in."""
from .engine import Chat, ChatError, Host

__all__ = ["Chat", "ChatError", "Host"]

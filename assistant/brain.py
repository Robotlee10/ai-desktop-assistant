"""The offline brain: question answering with zero internet.

Rule/intent based, standard library only -- this is deliberate. The
proposal's core promise is that the assistant *works* offline (Vosk
hears, this module thinks, eSpeak speaks). Intents covered:

- time / date / day of week (real clock)
- identity: its name, who you are (uses the recognised face's name)
- greetings, how-are-you, thank-you, goodbye
- "what can you do" -- the capability list
- simple arithmetic ("what is 12 times 7", "45 plus 30", "100 / 4")
- a small built-in joke set
- fallback: an honest "I don't know that yet" (triggers a head shake)

An optional online lookup can be added later behind the same
`respond()` interface -- the proposal keeps online as an enhancement,
never a dependency, so nothing here imports a network library.
"""
from __future__ import annotations

import ast
import datetime
import operator
import random
import re

JOKES = [
    "Why did the robot go on holiday? It needed to recharge its batteries.",
    "Why was the computer cold? It left its Windows open.",
    "What do you call a robot who always takes the longest route? R2 detour.",
]

CAPABILITIES = (
    "I can tell the time and date, do simple maths, tell a joke, "
    "recognise people who have enrolled, follow your face with my head, "
    "and chat -- all offline."
)

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub,
        ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Mod: operator.mod, ast.Pow: operator.pow}
_WORD_OPS = {"plus": "+", "minus": "-", "times": "*", "multiplied by": "*",
             "divided by": "/", "over": "/", "mod": "%"}


def safe_eval_arithmetic(expr: str) -> float | None:
    """Evaluate a pure arithmetic expression via AST -- never eval()."""
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return None

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        raise ValueError("not arithmetic")

    try:
        result = walk(tree)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return result


class Brain:
    """`now` is injectable so answers are unit-testable."""

    def __init__(self, now=datetime.datetime.now, rng=None):
        self._now = now
        self._rng = rng or random.Random()

    def respond(self, text: str, user_name: str | None = None) -> tuple[str, str]:
        """Returns (reply, gesture) where gesture is 'nod', 'shake' or ''."""
        t = " ".join((text or "").strip().lower().split())
        if not t:
            return "I did not catch that.", "shake"

        now = self._now()
        if re.search(r"\btime\b", t) and ("what" in t or "tell" in t or "current" in t):
            return f"The time is {now:%I:%M %p}.", "nod"
        if "date" in t or "today" in t and ("what" in t or "is it" in t):
            return f"Today is {now:%A, %d %B %Y}.", "nod"
        if "day" in t and ("what" in t or "which" in t):
            return f"It is {now:%A}.", "nod"
        if "your name" in t:
            return "I am your desktop assistant, built by the group.", "nod"
        if "who am i" in t:
            if user_name:
                return f"You are {user_name} -- I recognised your face.", "nod"
            return ("I can see you, but you are not enrolled, "
                    "so I do not know your name."), "shake"
        if "what can you do" in t or t == "help":
            return CAPABILITIES, "nod"
        if "joke" in t:
            return self._rng.choice(JOKES), "nod"
        if "how are you" in t:
            return "I am running well, thank you. All systems offline and happy.", "nod"
        if t.startswith(("hello", "hi", "hey")) or "good morning" in t or "good afternoon" in t or "good evening" in t:
            greet = f"Hello, {user_name}." if user_name else "Hello."
            return f"{greet} How can I help?", "nod"
        if "thank" in t:
            return "You are welcome.", "nod"
        if "bye" in t or "goodbye" in t or "good night" in t:
            return "Goodbye. I will be here when you come back.", "nod"

        maths = self._try_maths(t)
        if maths is not None:
            return maths, "nod"

        return ("I do not know that yet. I work offline, so my knowledge "
                "is limited to what I was built with."), "shake"

    @staticmethod
    def _try_maths(t: str) -> str | None:
        expr = t
        for word, sym in _WORD_OPS.items():
            expr = expr.replace(word, sym)
        expr = expr.replace("what is", "").replace("calculate", "").strip(" ?")
        if not re.fullmatch(r"[0-9\.\+\-\*/%\(\) ]+", expr or ""):
            return None
        if not any(op in expr for op in "+-*/%"):
            return None
        result = safe_eval_arithmetic(expr)
        if result is None:
            return "I could not work that out."
        shown = int(result) if result == int(result) else round(result, 4)
        return f"That is {shown}."

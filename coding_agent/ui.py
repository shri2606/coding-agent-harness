"""Terminal presentation layer.

Knows nothing about LLMs, providers or tools - it only receives plain strings
and dicts and decides how they look.
"""

import json
from contextlib import contextmanager

from rich.console import Console, Group
from rich.markdown import Markdown
from rich.padding import Padding
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

ACCENT = "#7aa2f7"
USER = "#9ece6a"
TOOL = "#e0af68"
MUTED = "#565f89"

MAX_TOOL_OUTPUT_LINES = 12


class UI:
    def __init__(self):
        self.console = Console()
        self._totals = {}

    # ---------------------------------------------------------------- input

    def banner(self):
        self.console.print()
        self.console.print(
            Rule(Text(" coding agent ", style=f"bold {ACCENT}"), style=MUTED)
        )
        self.console.print(
            Padding(Text("ctrl-d to exit", style=MUTED), (0, 0, 0, 2))
        )

    def ask(self):
        self.console.print()
        try:
            return self.console.input(f"[bold {USER}]>[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            self.console.print()
            return ""

    # --------------------------------------------------------------- output

    def user(self, text):
        self.console.print(
            Padding(Text(text.strip(), style=f"bold {USER}"), (1, 0, 0, 2))
        )

    def agent(self, text):
        self.console.print(
            Padding(
                Group(
                    Text("agent", style=f"bold {ACCENT}"),
                    Padding(Markdown(text.strip()), (1, 0, 0, 0)),
                ),
                (1, 2, 0, 2),
            )
        )

    def tool(self, name, args, result):
        header = Text.assemble(
            (f"{name} ", f"bold {TOOL}"),
            (self._format_args(args), MUTED),
        )
        self.console.print(
            Padding(
                Panel(
                    Group(header, Rule(style=MUTED), self._format_result(result)),
                    border_style=MUTED,
                    padding=(0, 1),
                ),
                (1, 2, 0, 2),
            )
        )

    def replay(self, messages):
        """Redraw a loaded transcript so the screen matches the history.

        This consumes plain dicts loaded from JSON, which is why every method
        here was kept to primitives - user, agent and tool are reused as they
        stand.
        """
        results = {
            m["tool_call_id"]: m["content"] for m in messages if m["role"] == "tool"
        }
        for message in messages:
            if message["role"] == "user":
                self.user(message["content"])
            elif message["role"] == "assistant":
                if message.get("content"):
                    self.agent(message["content"])
                for call in message.get("tool_calls") or []:
                    self.tool(
                        call["function"]["name"],
                        json.loads(call["function"]["arguments"]),
                        results.get(call["id"], ""),
                    )

    def note(self, text):
        """A message from the harness, not from the model."""
        self.console.print(Padding(Text(text.strip(), style=MUTED), (1, 0, 0, 2)))

    def resumed(self, messages):
        count = len([m for m in messages if m["role"] != "system"])
        self.note(f"resumed · {count} messages")

    def pick(self, prompt, rows):
        """Number the rows, read a choice, return its index or None."""
        table = Table.grid(padding=(0, 2))
        table.add_column(style=f"bold {ACCENT}", justify="right")
        table.add_column(style=MUTED)
        for index, row in enumerate(rows, 1):
            table.add_row(str(index), row)

        self.console.print(Padding(table, (1, 2, 0, 2)))
        self.console.print(
            Padding(Text("enter to cancel", style=MUTED), (0, 0, 0, 2))
        )

        try:
            answer = self.console.input(f"\n[bold {USER}]{prompt}>[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            self.console.print()
            return None

        if not answer.isdigit() or not 1 <= int(answer) <= len(rows):
            return None
        return int(answer) - 1

    def approve(self, reason):
        """Anything that isn't a yes - including Ctrl-C and a bare Enter - is no."""
        self.console.print(Padding(Text(reason, style=f"bold {TOOL}"), (1, 0, 0, 2)))
        try:
            answer = self.console.input(f"  [bold {USER}]allow? (y/n)>[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            self.console.print()
            return False
        return answer.lower().startswith("y")

    def injection(self, text):
        """Render what we are appending, so the added context is visible."""
        self.console.print(
            Padding(
                Panel(
                    Text(text.strip(), style=MUTED),
                    title=Text("injected", style=MUTED),
                    title_align="left",
                    border_style=MUTED,
                    padding=(0, 1),
                ),
                (1, 2, 0, 2),
            )
        )

    def debug(self, payload):
        self.console.print(
            Padding(Text(json.dumps(payload, indent=2), style=MUTED), (1, 0, 0, 2))
        )

    @contextmanager
    def working(self, label="thinking"):
        with self.console.status(
            Text(label, style=MUTED), spinner="dots", spinner_style=ACCENT
        ):
            yield

    # ---------------------------------------------------------------- usage

    def usage(self, stats):
        for key, value in stats.items():
            self._totals[key] = self._totals.get(key, 0) + (value or 0)

        parts = " · ".join(
            f"{value:,} {key.replace('_tokens', '')}"
            for key, value in stats.items()
            if value
        )
        self.console.print(Padding(Text(parts, style=MUTED), (1, 0, 0, 2)))

    def summary(self):
        if not self._totals:
            return

        table = Table.grid(padding=(0, 2))
        table.add_column(style=MUTED)
        table.add_column(style=f"bold {ACCENT}", justify="right")
        for key, value in self._totals.items():
            table.add_row(key.replace("_", " "), f"{value:,}")

        self.console.print(Padding(table, (1, 2)))
        self.console.print(Rule(style=MUTED))
        self.console.print()

    # -------------------------------------------------------------- helpers

    def _format_args(self, args):
        if len(args) == 1:
            return str(next(iter(args.values())))
        return json.dumps(args)

    def _format_result(self, result):
        lines = result.strip().splitlines() or ["(no output)"]
        shown = lines[:MAX_TOOL_OUTPUT_LINES]
        body = Text("\n".join(shown), style=MUTED)
        hidden = len(lines) - len(shown)
        if hidden > 0:
            body.append(f"\n… {hidden} more lines", style=f"italic {TOOL}")
        return body


ui = UI()
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Iterable

from ..models import CommandResult, RepositoryState


class GitCommandError(RuntimeError):
    def __init__(self, result: CommandResult):
        super().__init__(result.output)
        self.result = result


class GitService:
    """Single argument-array execution boundary for local Git operations."""

    def __init__(self, repository: str | Path, timeout: int = 600):
        self.repository = Path(repository).expanduser().resolve()
        self.timeout = timeout

    def execute(
        self,
        *args: str,
        timeout: int | None = None,
        check: bool = True,
        input_text: str | None = None,
    ) -> CommandResult:
        command = ("git", *map(str, args))
        try:
            if input_text is not None:
                # Bytes on stdin keep LF intact on Windows. text=True would
                # translate newlines to CRLF and break `git apply` patches.
                process = subprocess.run(
                    command,
                    cwd=self.repository,
                    input=input_text.encode("utf-8"),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=timeout or self.timeout,
                )
                stdout = self._as_text(process.stdout)
                stderr = self._as_text(process.stderr)
                returncode = process.returncode
            else:
                text_process = subprocess.run(
                    command,
                    cwd=self.repository,
                    text=True,
                    capture_output=True,
                    timeout=timeout or self.timeout,
                    encoding="utf-8",
                    errors="replace",
                )
                stdout, stderr = text_process.stdout, text_process.stderr
                returncode = text_process.returncode
            result = CommandResult(
                args=command,
                cwd=self.repository,
                returncode=returncode,
                stdout=stdout,
                stderr=stderr,
            )
        except subprocess.TimeoutExpired as exc:
            result = CommandResult(
                args=command,
                cwd=self.repository,
                returncode=124,
                stdout=self._as_text(exc.stdout),
                stderr=self._as_text(exc.stderr) or f"Timed out after {timeout or self.timeout} seconds.",
                timed_out=True,
            )
        if check and not result.ok:
            raise GitCommandError(result)
        return result

    @staticmethod
    def _as_text(value) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
        return str(value)

    def text(self, *args: str, **kwargs) -> str:
        # Parsing callers need the real stdout (empty means empty), unlike
        # CommandResult.output which substitutes a display sentinel.
        result = self.execute(*args, **kwargs)
        return "\n".join(x for x in (result.stdout.strip(), result.stderr.strip()) if x)

    def lines(self, *args: str, **kwargs) -> list[str]:
        value = self.execute(*args, **kwargs).stdout
        return [line for line in value.splitlines() if line]

    def repository_state(self) -> RepositoryState:
        state = RepositoryState(root=self.repository)
        state.branch = self.execute("branch", "--show-current").stdout.strip()
        state.head = self.execute("rev-parse", "HEAD").stdout.strip()
        state.changed_paths = self.lines("status", "--porcelain=v1")
        upstream = self.execute(
            "rev-parse",
            "--abbrev-ref",
            "--symbolic-full-name",
            "@{u}",
            check=False,
        )
        if upstream.ok:
            state.upstream = upstream.stdout.strip()
            state.ahead = int(self.execute("rev-list", "--count", "@{u}..HEAD").stdout.strip())
            state.behind = int(self.execute("rev-list", "--count", "HEAD..@{u}").stdout.strip())
        return state

    def ensure_clean(self) -> None:
        state = self.repository_state()
        if not state.clean:
            raise RuntimeError("Commit or stash local changes before continuing.")

    def verify_ref(self, ref: str, object_type: str | None = None) -> str:
        expression = f"{ref}^{{{object_type}}}" if object_type else ref
        return self.execute("rev-parse", "--verify", expression).stdout.strip()

    def create_safety_branch(self, name: str, start_point: str = "HEAD") -> str:
        self.execute("branch", name, start_point)
        return name

    def run_many(self, commands: Iterable[Iterable[str]]) -> list[CommandResult]:
        return [self.execute(*tuple(command)) for command in commands]


"""Dependency-free exception types shared across core layers."""


class GitError(RuntimeError):
    """A Git operation failed with a user-presentable message."""

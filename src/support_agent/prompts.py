"""Prompt loading, with the git revision of each prompt file recorded for tracing.

Prompts live in source control rather than a prompt manager so that a trace can be tied to
the exact text that produced it. The revision below is the commit that last touched the file,
which is what makes an old trace reproducible.
"""

import subprocess
from functools import lru_cache

from support_agent.settings import get_settings


@lru_cache(maxsize=8)
def load(name: str) -> str:
    path = get_settings().prompts_dir / f"{name}.md"
    return path.read_text(encoding="utf-8").strip()


@lru_cache(maxsize=8)
def revision(name: str) -> str:
    """Short git SHA of the commit that last modified this prompt.

    Returns "uncommitted" when the file has local changes, because a trace pointing at a
    commit whose content differs from what actually ran would be worse than no revision.
    """
    path = get_settings().prompts_dir / f"{name}.md"
    try:
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--", str(path)],
            capture_output=True,
            text=True,
            cwd=path.parent,
            check=True,
        ).stdout.strip()
        if dirty:
            return "uncommitted"
        return subprocess.run(
            ["git", "log", "-1", "--format=%h", "--", str(path)],
            capture_output=True,
            text=True,
            cwd=path.parent,
            check=True,
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"

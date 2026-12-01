"""A small local stand-in for a Managed Agents memory store.

It copies the behaviours this demo relies on, as documented on
https://platform.claude.com/docs/en/managed-agents/memory (read 2026-12-01):

- each memory is a text document addressed by a path;
- "Create does not overwrite" (create fails if the path exists);
- updates can carry a ``content_sha256`` precondition (optimistic concurrency);
- every change appends an immutable version (here: one JSON line in versions.jsonl);
- a store can be mounted ``read_only`` for the agent, which rejects writes.

In production the connector talks to the real memory store API instead
(see connector/managed_backend.py). The agent never gets a writable handle.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class Conflict(Exception):
    """The path already exists (create) or the content changed since it was read (update)."""


class NotFound(KeyError):
    pass


class ReadOnlyStore(PermissionError):
    """Raised when something holding a read-only handle tries to write."""


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class MemoryStore:
    def __init__(self, root: str | Path, name: str, read_only: bool = False):
        self.name = name
        self.read_only = read_only
        self.base = Path(root) / name
        self.mem_dir = self.base / "memories"
        self.log = self.base / "versions.jsonl"
        if not read_only:
            self.mem_dir.mkdir(parents=True, exist_ok=True)

    # ---------- paths ----------
    def _file(self, path: str) -> Path:
        if not path.startswith("/") or ".." in path.split("/"):
            raise ValueError(f"bad memory path: {path!r}")
        return self.mem_dir / path.lstrip("/")

    @contextmanager
    def _lock(self):
        self.base.mkdir(parents=True, exist_ok=True)
        with open(self.base / ".lock", "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def _guard(self):
        if self.read_only:
            raise ReadOnlyStore(f"store '{self.name}' is mounted read_only")

    def _version(self, operation: str, path: str, content: str | None, actor: str, note: str = ""):
        entry = {
            "at": now_iso(),
            "operation": operation,
            "path": path,
            "actor": actor,
            "content_sha256": sha256(content) if content is not None else None,
            "content": content,
        }
        if note:
            entry["note"] = note
        with open(self.log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    # ---------- reads ----------
    def get(self, path: str) -> dict:
        f = self._file(path)
        if not f.is_file():
            raise NotFound(path)
        content = f.read_text(encoding="utf-8")
        return {"path": path, "content": content, "content_sha256": sha256(content)}

    def list(self, path_prefix: str = "/") -> list[dict]:
        if not path_prefix.endswith("/"):
            raise ValueError("path_prefix must end with /")
        start = self._file(path_prefix) if path_prefix != "/" else self.mem_dir
        if not start.is_dir():
            return []
        out = []
        for f in sorted(start.rglob("*")):
            if f.is_file() and not f.name.startswith("."):
                rel = "/" + f.relative_to(self.mem_dir).as_posix()
                out.append(self.get(rel))
        return out

    def versions(self) -> list[dict]:
        if not self.log.is_file():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines() if line.strip()]

    # ---------- writes ----------
    def create(self, path: str, content: str, actor: str) -> dict:
        self._guard()
        f = self._file(path)
        f.parent.mkdir(parents=True, exist_ok=True)
        with self._lock():
            if f.exists():
                raise Conflict(f"{path} already exists")
            # Write the whole content to a temporary file first, then link it into place.
            # A failed write (disk full, I/O error) leaves nothing at `path`, so a retry
            # starts clean instead of finding an empty file that looks like an active rule.
            tmp = f.with_name(f".{f.name}.{os.getpid()}.tmp")
            try:
                with open(tmp, "x", encoding="utf-8") as fh:
                    fh.write(content)
                    fh.flush()
                    os.fsync(fh.fileno())
                try:
                    os.link(tmp, f)
                except FileExistsError:
                    raise Conflict(f"{path} already exists")
            finally:
                try:
                    os.unlink(tmp)
                except FileNotFoundError:
                    pass
            self._version("created", path, content, actor)
        return self.get(path)

    def update(self, path: str, content: str, actor: str, precondition_sha256: str | None = None) -> dict:
        self._guard()
        with self._lock():
            current = self.get(path)
            if precondition_sha256 is not None and current["content_sha256"] != precondition_sha256:
                raise Conflict(f"{path} changed since it was read")
            f = self._file(path)
            tmp = f.with_name(f".{f.name}.{os.getpid()}.tmp")
            try:
                tmp.write_text(content, encoding="utf-8")
                os.replace(tmp, f)
            finally:
                if tmp.exists():
                    tmp.unlink()
            self._version("modified", path, content, actor)
        return self.get(path)

    def delete(self, path: str, actor: str, note: str = "") -> None:
        self._guard()
        with self._lock():
            f = self._file(path)
            if not f.is_file():
                raise NotFound(path)
            f.unlink()
            self._version("deleted", path, None, actor, note)

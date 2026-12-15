#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#

"""The byte stream under the SIL contract (``SIL_CONTRACT.md`` section 2).

:class:`Transport` is all :mod:`.session` uses: send bytes, receive an
exact number of bytes within a time limit, close. :class:`Listener` makes
the socket kind the contract names: a Unix-domain socket in a private
folder on Linux, TCP on 127.0.0.1 on Windows (or when asked).
A serial or UDP link would be another :class:`Transport`.
"""

from __future__ import annotations

import os
import select
import shutil
import socket
import sys
import tempfile
import time
from abc import ABC, abstractmethod
from pathlib import Path
from collections.abc import Callable

from .contract import SilError

# sockaddr_un.sun_path holds 108 bytes on Linux; 100 leaves a margin.
_MAX_UNIX_PATH = 100


class SilTimeout(SilError):
    """Nothing (or not enough) arrived in time."""


class SilLinkClosed(SilError):
    """The other side closed the link or it failed."""


class Transport(ABC):
    """A reliable, ordered byte stream."""

    @abstractmethod
    def send(self, data: bytes, timeout_s: float | None = None) -> None:
        """Sends every byte, or raises :class:`SilLinkClosed`. Raises
        :class:`SilTimeout` when the other side neither takes nor sends
        anything for ``timeout_s`` (``None``: wait for ever). Whatever
        arrives while sending is kept for :meth:`receive`, so a peer that
        is itself blocked writing can never hold up a send."""

    @abstractmethod
    def receive(self, size: int, timeout_s: float | None) -> bytes:
        """Exactly ``size`` bytes. Raises :class:`SilTimeout` when they have
        not all arrived within ``timeout_s`` (``None``: wait for ever); the
        bytes that did arrive are kept for the next call. Raises
        :class:`SilLinkClosed` when the link closes."""

    @abstractmethod
    def close(self) -> None:
        """Closes the link (twice is harmless)."""


class SocketTransport(Transport):
    """A connected stream socket."""

    def __init__(self, sock: socket.socket):
        self._sock = sock
        self._pending = bytearray()
        self._eof = False  # the other side has closed its end
        if sock.family == socket.AF_INET:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def send(self, data: bytes, timeout_s: float | None = None) -> None:
        # Not sendall: the flight software writes one OUTPUT per STEP and,
        # while nobody reads them (steps past their deadline), both socket
        # buffers fill and each side waits for the other for ever. Reading
        # while sending breaks that cycle.
        # The time limit counts from the last bytes the peer took or sent, and
        # once it has run out the socket is tried once more without waiting:
        # a stall of this process (a loaded machine, a debugger) is not the
        # flight software's silence. Bytes it sends count: a peer answering a
        # backlog of steps is working, though the socket may take nothing
        # for longer than the limit (Windows reopens a full receive window
        # only once the reader has freed much of it; SRelD K-14).
        view = memoryview(data)
        end = None if timeout_s is None else time.perf_counter() + max(0.0, timeout_s)
        try:
            self._sock.setblocking(False)
            while view:
                remaining = None if end is None else max(0.0, end - time.perf_counter())
                readable, writable, _ = select.select([] if self._eof else [self._sock], [self._sock], [],
                                                      remaining)
                heard = bool(readable) and self._read_available()
                sent = 0
                if writable:
                    try:
                        sent = self._sock.send(view)
                    except (BlockingIOError, InterruptedError):
                        pass
                    view = view[sent:]
                if (sent or heard) and end is not None:
                    end = time.perf_counter() + max(0.0, timeout_s)
                elif remaining == 0.0:
                    raise SilTimeout(f"the flight software took nothing for {timeout_s:.3g} s")
        except OSError as exc:
            raise SilLinkClosed(f"the link to the flight software failed while sending ({exc})") from None
        finally:
            try:
                self._sock.setblocking(True)
            except OSError:
                pass

    def _read_available(self) -> bool:
        """Keeps what has already arrived, without waiting; whether any had."""
        try:
            chunk = self._sock.recv(65536)
        except (BlockingIOError, InterruptedError):
            return False
        if chunk:
            self._pending += chunk
        else:
            self._eof = True
        return bool(chunk)

    def receive(self, size: int, timeout_s: float | None) -> bytes:
        end = None if timeout_s is None else time.perf_counter() + max(0.0, timeout_s)
        while len(self._pending) < size:
            if self._eof:
                raise SilLinkClosed("the flight software closed the link")
            remaining = None if end is None else end - time.perf_counter()
            if remaining is not None and remaining <= 0.0:
                # Out of time, but what has already arrived still counts
                # (and must be read, or it piles up unread).
                try:
                    self._sock.setblocking(False)
                    self._read_available()
                except OSError as exc:
                    raise SilLinkClosed(f"the link to the flight software failed ({exc})") from None
                finally:
                    try:
                        self._sock.setblocking(True)
                    except OSError:
                        pass
                if len(self._pending) >= size:
                    break
                raise SilTimeout(f"waited {timeout_s:.3g} s")
            try:
                self._sock.settimeout(remaining)
                chunk = self._sock.recv(max(65536, size - len(self._pending)))
            except TimeoutError:
                raise SilTimeout(f"waited {timeout_s:.3g} s") from None
            except OSError as exc:
                raise SilLinkClosed(f"the link to the flight software failed ({exc})") from None
            if not chunk:
                raise SilLinkClosed("the flight software closed the link")
            self._pending += chunk
        data = bytes(self._pending[:size])
        del self._pending[:size]
        return data

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass


class Listener:
    """Where the flight software connects. ``kind`` is ``"unix"``,
    ``"tcp"`` or ``"auto"`` (Unix-domain where there is one, else TCP)."""

    def __init__(self, kind: str = "auto"):
        if kind == "auto":
            kind = "tcp" if sys.platform == "win32" or not hasattr(socket, "AF_UNIX") else "unix"
        self.kind = kind
        self._folder: Path | None = None
        if kind == "unix":
            self._folder = Path(tempfile.mkdtemp(prefix="sms-sil-"))  # mode 0700
            path = self._folder / "fsw.sock"
            if len(str(path)) > _MAX_UNIX_PATH:
                shutil.rmtree(self._folder, ignore_errors=True)
                self._folder = Path(tempfile.mkdtemp(prefix="sms-sil-", dir="/tmp"))
                path = self._folder / "fsw.sock"
            self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._sock.bind(str(path))
            os.chmod(path, 0o600)
            self.address = f"unix:{path}"
        elif kind == "tcp":
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._sock.bind(("127.0.0.1", 0))
            self.address = f"tcp:127.0.0.1:{self._sock.getsockname()[1]}"
        else:
            raise ValueError(f"unknown transport kind {kind!r}")
        self._sock.listen(1)

    def accept(self, timeout_s: float | None, gone: Callable[[], str | None] = lambda: None) -> SocketTransport:
        """The first connection within ``timeout_s`` (None: no limit, debug
        mode). ``gone()`` is asked between waits; a reason from it (the
        program exited) ends the wait."""
        end = None if timeout_s is None else time.perf_counter() + timeout_s
        while True:
            reason = gone()
            if reason:
                raise SilLinkClosed(reason)
            remaining = 0.1 if end is None else end - time.perf_counter()
            if remaining <= 0.0:
                raise SilTimeout(f"the flight software did not connect within {timeout_s:.3g} s")
            self._sock.settimeout(min(0.1, remaining))
            try:
                connection, _ = self._sock.accept()
            except TimeoutError:
                continue
            return SocketTransport(connection)

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass
        if self._folder is not None:
            shutil.rmtree(self._folder, ignore_errors=True)
            self._folder = None

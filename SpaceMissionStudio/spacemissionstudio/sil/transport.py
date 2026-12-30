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
:class:`PipeLink` makes the address ``pipe:``: two pipes whose program
ends the program inherits, so no socket is opened (slice FIL-06,
decision FIL-3). :func:`open_link` makes either.
A serial or UDP link would be another :class:`Transport`.
"""

from __future__ import annotations

import os
import select
import shutil
import socket
import sys
import tempfile
import threading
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

    #: What makes the transport of the connected socket. A run with the part in C++ sets another one.
    transport_of: Callable = SocketTransport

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

    def popen_options(self) -> dict:
        """Nothing: the program connects to :attr:`address` itself."""
        return {}

    def started(self) -> None:
        """Nothing to do once the program runs (see :meth:`PipeLink.started`)."""

    def accept(self, timeout_s: float | None, gone: Callable[[], str | None] = lambda: None) -> Transport:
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
            return self.transport_of(connection)

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass
        if self._folder is not None:
            shutil.rmtree(self._folder, ignore_errors=True)
            self._folder = None


class PipeTransport(Transport):
    """The simulation's ends of two pipes: frames come in on ``read_fd``
    and go out on ``write_fd`` (both file descriptors of this process).

    A thread reads all the time, so a program that is itself blocked
    writing never holds up a send (as :meth:`SocketTransport.send` reads
    while it sends). Another thread writes, so a send can have a time
    limit on every platform: Windows cannot wait on a pipe with
    ``select``."""

    _CHUNK = 65536  # [B]

    def __init__(self, read_fd: int, write_fd: int):
        self._read_fd = read_fd
        self._write_fd = write_fd
        self._lock = threading.Condition()
        self._pending = bytearray()
        self._eof = False  # the program closed its write end, or reading failed
        self._heard = 0  # a counter of chunks read, for the send time limit
        self._closed = False
        self._reader = threading.Thread(target=self._read_loop, name="sil-pipe-reader", daemon=True)
        self._reader.start()
        self._out: bytes | None = None  # what the writer thread writes now
        self._written = 0  # bytes of it written so far
        self._write_error: str | None = None
        self._writer = threading.Thread(target=self._write_loop, name="sil-pipe-writer", daemon=True)
        self._writer.start()

    # Each thread closes its own descriptor when it ends, never another thread: a descriptor closed under a
    # thread that is about to use it could meanwhile be given to another file.
    def _read_loop(self) -> None:
        while True:
            try:
                chunk = os.read(self._read_fd, self._CHUNK)
            except OSError:
                chunk = b""
            with self._lock:
                if chunk:
                    self._pending += chunk
                    self._heard += 1
                else:
                    self._eof = True
                self._lock.notify_all()
            if not chunk:
                _close_fd(self._read_fd)
                return

    def _write_loop(self) -> None:
        while True:
            with self._lock:
                while self._out is None and not self._closed:
                    self._lock.wait()
                if self._closed:
                    break
                data = self._out
                start = self._written
            try:
                sent = os.write(self._write_fd, data[start:start + self._CHUNK])
            except OSError as exc:
                with self._lock:
                    self._write_error = str(exc) or type(exc).__name__
                    self._out = None
                    self._lock.notify_all()
                break
            with self._lock:
                self._written += sent
                if self._written >= len(data):
                    self._out = None
                self._lock.notify_all()
        # The write end closes: the program sees the end of the stream after the last frame and exits.
        _close_fd(self._write_fd)

    def send(self, data: bytes, timeout_s: float | None = None) -> None:
        # The time limit counts from the last bytes the program took or sent, as in SocketTransport.send.
        if not data:
            return
        with self._lock:
            if self._write_error is not None or self._closed:
                raise SilLinkClosed(f"the link to the flight software failed while sending ({self._write_error})")
            self._out, self._written = bytes(data), 0
            self._lock.notify_all()
            seen = (self._written, self._heard)
            end = None if timeout_s is None else time.perf_counter() + max(0.0, timeout_s)
            while self._out is not None:
                if self._write_error is not None:
                    break
                remaining = None if end is None else end - time.perf_counter()
                if remaining is not None and remaining <= 0.0:
                    raise SilTimeout(f"the flight software took nothing for {timeout_s:.3g} s")
                self._lock.wait(remaining)
                now = (self._written, self._heard)
                if now != seen and end is not None:
                    seen = now
                    end = time.perf_counter() + max(0.0, timeout_s)
            if self._write_error is not None:
                raise SilLinkClosed(f"the link to the flight software failed while sending ({self._write_error})")

    def receive(self, size: int, timeout_s: float | None) -> bytes:
        end = None if timeout_s is None else time.perf_counter() + max(0.0, timeout_s)
        with self._lock:
            while len(self._pending) < size:
                if self._eof:
                    raise SilLinkClosed("the flight software closed the link")
                remaining = None if end is None else end - time.perf_counter()
                if remaining is not None and remaining <= 0.0:
                    raise SilTimeout(f"waited {timeout_s:.3g} s")
                self._lock.wait(remaining)
            data = bytes(self._pending[:size])
            del self._pending[:size]
            return data

    def close(self) -> None:
        """Ends the link: the writer thread closes the write end (at once
        unless it is in the middle of a write), and the reader thread
        closes the read end once the program has closed its own."""
        with self._lock:
            self._closed = True
            self._out = None
            self._lock.notify_all()


class PipeLink:
    """The ``pipe:`` address (slice FIL-06): two pipes made before the
    program starts. The program inherits one end of each; their numbers
    are in :attr:`address` (``pipe:<read>,<write>``, the program's view;
    on Windows the numbers are handles). Neither is standard input or
    output, so what the program prints never mixes with the frames.

    The caller starts the program with :meth:`popen_options`, then calls
    :meth:`started` (it closes this process's copies of the program's
    ends, so a program that exits closes the link)."""

    kind = "pipe"
    transport_of: Callable = PipeTransport  # as Listener.transport_of

    def __init__(self):
        to_program_read, to_program_write = os.pipe()
        from_program_read, from_program_write = os.pipe()
        self._child = (to_program_read, from_program_write)
        self._ours = (from_program_read, to_program_write)
        if sys.platform == "win32":
            import msvcrt

            handles = [msvcrt.get_osfhandle(fd) for fd in self._child]
            for handle in handles:
                os.set_handle_inheritable(handle, True)
            self._handles = handles
        else:
            for fd in self._child:
                os.set_inheritable(fd, True)
            self._handles = list(self._child)
        self.address = f"pipe:{self._handles[0]},{self._handles[1]}"
        self._transport: PipeTransport | None = None

    def popen_options(self) -> dict:
        """What :class:`subprocess.Popen` needs so the program inherits its
        two ends, and nothing else."""
        if sys.platform == "win32":
            import subprocess

            info = subprocess.STARTUPINFO()
            info.lpAttributeList = {"handle_list": list(self._handles)}
            return {"startupinfo": info, "close_fds": True}
        return {"pass_fds": tuple(self._child), "close_fds": True}

    def started(self) -> None:
        """Closes this process's copies of the program's ends."""
        for fd in self._child:
            _close_fd(fd)
        self._child = ()

    def accept(self, timeout_s: float | None, gone: Callable[[], str | None] = lambda: None) -> Transport:
        """The transport at once: a pipe has no connection to wait for.
        The handshake's own time limit covers a program that never sends
        ``HELLO``. ``gone()`` is asked once, as :meth:`Listener.accept` does."""
        reason = gone()
        if reason:
            raise SilLinkClosed(reason)
        if self._transport is None:
            self._transport = self.transport_of(*self._ours)
        return self._transport

    def close(self) -> None:
        self.started()
        if self._transport is not None:
            self._transport.close()
        else:
            for fd in self._ours:
                _close_fd(fd)
        self._ours = ()


def _close_fd(fd: int) -> None:
    try:
        os.close(fd)
    except OSError:
        pass


def open_link(kind: str = "auto"):
    """A :class:`Listener` for ``"unix"``, ``"tcp"`` or ``"auto"``, or a
    :class:`PipeLink` for ``"pipe"``. Each has ``kind``, ``address``,
    ``popen_options()``, ``started()``, ``accept()`` and ``close()``."""
    if kind == "pipe":
        return PipeLink()
    return Listener(kind)

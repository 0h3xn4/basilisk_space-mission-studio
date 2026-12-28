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
"""Writes the native stacks of a Windows process that crashes (SRelD K-44).

``python tests/crash_debugger.py <process id> <file>`` attaches to the
process as a debugger and waits. When the process has an exception that
nothing handles, or a fail-fast (as Qt's ``qFatal`` ends a process on
Windows, unseen by any handler inside it), it writes the exception and
the stack of every thread to the file, and the process ends as it would
have without a debugger. A process that ends normally leaves no file.

It needs nothing but Python: the stacks are walked with ``dbghelp.dll``,
which is a part of Windows. A frame is named by its file and the nearest
exported function before it, as the libraries carry no debug information
(decision WIN-10).
Before (decision K44-6) this was done with ProcDump, cdb and
symbols, all three downloaded from Microsoft."""

import ctypes
import ctypes.wintypes as wt
import sys
from pathlib import Path

# Debug events and how a debugger answers them (Windows SDK, winbase.h, winnt.h)
EXCEPTION, CREATE_THREAD, CREATE_PROCESS, EXIT_THREAD, EXIT_PROCESS, LOAD_DLL = 1, 2, 3, 4, 5, 6
GO_ON, NOT_HANDLED = 0x00010002, 0x80010001
BREAKPOINT = 0x80000003
FOREVER = 0xFFFFFFFF
CONTEXT_SIZE, CONTEXT_FULL = 1232, 0x0010000B  # x86-64
CONTEXT_FLAGS_AT, RSP_AT, RBP_AT, RIP_AT = 0x30, 0x98, 0xA0, 0xF8
AMD64 = 0x8664
FLAT = 3  # AddrModeFlat
MOST_FRAMES = 80
NAME_ROOM = 512
UNDECORATED = 0x2 | 0x4  # SYMOPT_UNDNAME, SYMOPT_DEFERRED_LOADS


class ExceptionRecord(ctypes.Structure):
    _fields_ = [("code", wt.DWORD), ("flags", wt.DWORD), ("nested", ctypes.c_void_p), ("address", ctypes.c_void_p),
                ("count", wt.DWORD), ("information", ctypes.c_uint64 * 15)]


class ExceptionEvent(ctypes.Structure):
    _fields_ = [("record", ExceptionRecord), ("first_chance", wt.DWORD)]


class CreateThreadEvent(ctypes.Structure):
    _fields_ = [("thread", wt.HANDLE), ("local_base", ctypes.c_void_p), ("start", ctypes.c_void_p)]


class CreateProcessEvent(ctypes.Structure):
    _fields_ = [("file", wt.HANDLE), ("process", wt.HANDLE), ("thread", wt.HANDLE), ("rest", ctypes.c_uint64 * 6)]


class LoadDllEvent(ctypes.Structure):
    _fields_ = [("file", wt.HANDLE), ("rest", ctypes.c_uint64 * 4)]


class EventDetail(ctypes.Union):
    _fields_ = [("exception", ExceptionEvent), ("create_thread", CreateThreadEvent),
                ("create_process", CreateProcessEvent), ("load_dll", LoadDllEvent), ("exit_code", wt.DWORD)]


class DebugEvent(ctypes.Structure):
    _fields_ = [("kind", wt.DWORD), ("process_id", wt.DWORD), ("thread_id", wt.DWORD), ("detail", EventDetail)]


class Address(ctypes.Structure):
    _fields_ = [("offset", ctypes.c_uint64), ("segment", wt.WORD), ("mode", ctypes.c_int)]


class StackFrame(ctypes.Structure):  # STACKFRAME64
    _fields_ = [("at", Address), ("back", Address), ("frame", Address), ("stack", Address), ("store", Address),
                ("table", ctypes.c_void_p), ("parameters", ctypes.c_uint64 * 4), ("far", wt.BOOL),
                ("virtual", wt.BOOL), ("reserved", ctypes.c_uint64 * 3), ("help", ctypes.c_uint64 * 14)]


class Symbol(ctypes.Structure):  # SYMBOL_INFO with room for the name
    _fields_ = [("size", wt.ULONG), ("type", wt.ULONG), ("reserved", ctypes.c_uint64 * 2), ("index", wt.ULONG),
                ("length", wt.ULONG), ("module", ctypes.c_uint64), ("flags", wt.ULONG), ("value", ctypes.c_uint64),
                ("address", ctypes.c_uint64), ("register", wt.ULONG), ("scope", wt.ULONG), ("tag", wt.ULONG),
                ("name_length", wt.ULONG), ("name_room", wt.ULONG), ("name", ctypes.c_char * NAME_ROOM)]


SYMBOL_INFO_SIZE = 88  # [byte] SYMBOL_INFO with its own room of one character


class Debugger:
    """Waits for the crash of one process and writes its stacks."""

    def __init__(self, process_id: int, target: Path) -> None:
        self.process_id, self.target = process_id, target
        self.threads: dict[int, int] = {}  # id: handle
        self.process = None
        kernel = self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.WaitForDebugEvent.argtypes = [ctypes.POINTER(DebugEvent), wt.DWORD]
        kernel.ContinueDebugEvent.argtypes = [wt.DWORD, wt.DWORD, wt.DWORD]
        kernel.GetThreadContext.argtypes = [wt.HANDLE, ctypes.c_void_p]
        kernel.CloseHandle.argtypes = [wt.HANDLE]
        kernel.K32GetModuleFileNameExW.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.LPWSTR, wt.DWORD]

    def run(self) -> int:
        """Attach, follow the process to its end, and give 0; 1 when it cannot attach."""
        if not self.kernel.DebugActiveProcess(self.process_id):
            print(f"not attached: {ctypes.WinError(ctypes.get_last_error())}", file=sys.stderr)
            return 1
        self.kernel.DebugSetProcessKillOnExit(False)  # an end of this program does not end the process
        event, attached = DebugEvent(), False
        while self.kernel.WaitForDebugEvent(ctypes.byref(event), FOREVER):
            answer = GO_ON
            detail = event.detail
            if event.kind == CREATE_PROCESS:
                self.process = detail.create_process.process
                self.threads[event.thread_id] = detail.create_process.thread
                self._close(detail.create_process.file)
            elif event.kind == CREATE_THREAD:
                self.threads[event.thread_id] = detail.create_thread.thread
            elif event.kind == EXIT_THREAD:
                self.threads.pop(event.thread_id, None)
            elif event.kind == LOAD_DLL:
                self._close(detail.load_dll.file)
            elif event.kind == EXCEPTION:
                if not attached and detail.exception.record.code == BREAKPOINT:
                    attached = True  # the one that Windows sets to say that the debugger is there
                else:
                    answer = NOT_HANDLED  # the process's own handlers, then its end, as without a debugger
                    if not detail.exception.first_chance:
                        self._report(event.thread_id, detail.exception.record)
            self.kernel.ContinueDebugEvent(event.process_id, event.thread_id, answer)
            if event.kind == EXIT_PROCESS:
                return 0
        return 1

    def _close(self, handle) -> None:
        if handle:
            self.kernel.CloseHandle(handle)

    def _report(self, thread_id: int, record: ExceptionRecord) -> None:
        """Write the exception and all stacks; a fault in here is written too and changes nothing else."""
        try:
            stacks = Stacks(self.kernel, self.process)
            lines = [f"exception 0x{record.code:08X} at {stacks.name(record.address or 0)} in thread {thread_id}"]
            if record.count:
                lines.append("with " + ", ".join(f"0x{value:X}" for value in record.information[:min(record.count, 15)]))
            for thread, handle in sorted(self.threads.items(), key=lambda item: item[0] != thread_id):
                lines += [f"thread {thread}" + (" (the one that crashed)" if thread == thread_id else ""),
                          *(f"  {frame}" for frame in stacks.of(handle))]
            text = "\n".join(lines)
        except Exception as fault:  # noqa: BLE001 - evidence only
            text = f"exception 0x{record.code:08X} in thread {thread_id}; its stacks could not be read: {fault!r}"
        self.target.write_text(text + "\n", encoding="utf-8")


class Stacks:
    """Walks the threads of a stopped process with Windows' own ``dbghelp.dll``."""

    def __init__(self, kernel, process) -> None:
        self.kernel, self.process = kernel, process
        help_ = self.help = ctypes.WinDLL("dbghelp", use_last_error=True)
        help_.SymInitializeW.argtypes = [wt.HANDLE, wt.LPCWSTR, wt.BOOL]
        help_.SymGetModuleBase64.argtypes = [wt.HANDLE, ctypes.c_uint64]
        help_.SymGetModuleBase64.restype = ctypes.c_uint64
        help_.SymFromAddr.argtypes = [wt.HANDLE, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(Symbol)]
        help_.StackWalk64.argtypes = [wt.DWORD, wt.HANDLE, wt.HANDLE, ctypes.POINTER(StackFrame), ctypes.c_void_p,
                                      ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        help_.SymSetOptions(UNDECORATED)
        # A folder without symbols as the search path: none are looked for elsewhere, on a server least of all
        if not help_.SymInitializeW(process, str(Path(sys.executable).parent), True):
            raise ctypes.WinError(ctypes.get_last_error())

    def of(self, thread) -> list[str]:
        """The frames of ``thread``, the innermost first."""
        room = ctypes.create_string_buffer(CONTEXT_SIZE + 16)
        context = (ctypes.addressof(room) + 15) & ~15  # CONTEXT lies at a multiple of 16
        ctypes.c_uint32.from_address(context + CONTEXT_FLAGS_AT).value = CONTEXT_FULL
        if not self.kernel.GetThreadContext(thread, context):
            return [f"(not read: {ctypes.WinError(ctypes.get_last_error())})"]
        frame = StackFrame()
        for part, at in ((frame.at, RIP_AT), (frame.frame, RBP_AT), (frame.stack, RSP_AT)):
            part.offset, part.mode = ctypes.c_uint64.from_address(context + at).value, FLAT
        frames = []
        while len(frames) < MOST_FRAMES and self.help.StackWalk64(
                AMD64, self.process, thread, ctypes.byref(frame), context, None,
                ctypes.cast(self.help.SymFunctionTableAccess64, ctypes.c_void_p),
                ctypes.cast(self.help.SymGetModuleBase64, ctypes.c_void_p), None) and frame.at.offset:
            frames.append(self.name(frame.at.offset))
        return frames

    def name(self, address: int) -> str:
        """``file+offset (nearest exported function+offset)``."""
        base = self.help.SymGetModuleBase64(self.process, address)
        if not base:
            return f"0x{address:X}"
        path = ctypes.create_unicode_buffer(1024)
        self.kernel.K32GetModuleFileNameExW(self.process, base, path, len(path))
        symbol, past = Symbol(size=SYMBOL_INFO_SIZE, name_room=NAME_ROOM), ctypes.c_uint64()
        found = self.help.SymFromAddr(self.process, address, ctypes.byref(past), ctypes.byref(symbol))
        name = f" ({symbol.name.decode('utf-8', 'replace')}+0x{past.value:X})" if found else ""
        return f"{Path(path.value).name or hex(base)}+0x{address - base:X}{name}"


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python tests/crash_debugger.py <process id> <file>")
    sys.exit(Debugger(int(sys.argv[1]), Path(sys.argv[2])).run())

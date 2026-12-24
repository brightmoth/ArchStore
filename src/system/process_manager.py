"""Plain-Python Gio.Subprocess process manager for GTK."""

from __future__ import annotations

import gi

gi.require_version("Gio", "2.0")

from gi.repository import Gio, GLib


class GioProcessManager:
    def __init__(self):
        self.running = False

    def start(
            self,
            argv: list[str],
            on_output,
            on_finished,
            cwd: str | None = None) -> bool:
        if self.running:
            return False
        try:
            launcher = Gio.SubprocessLauncher.new(
                Gio.SubprocessFlags.STDOUT_PIPE |
                Gio.SubprocessFlags.STDERR_MERGE)
            if cwd:
                launcher.set_cwd(cwd)
            process = launcher.spawnv(argv)
        except GLib.Error as exc:
            on_finished(-1, str(exc))
            return True

        self.running = True

        stream = process.get_stdout_pipe()
        if stream is not None:
            stream.read_bytes_async(
                65536,
                GLib.PRIORITY_DEFAULT,
                None,
                lambda source, result:
                    self._read_output(
                        source,
                        result,
                        on_output,
                        on_finished,
                        process))
        process.wait_async(
            None,
            lambda source, result:
                self._wait_finished(
                    source,
                    result,
                    on_finished))
        return True

    def _read_output(
            self,
            stream,
            result,
            on_output,
            on_finished,
            process):
        del on_finished, process
        try:
            data = stream.read_bytes_finish(result)
        except GLib.Error:
            return
        if data is not None:
            text = bytes(data.get_data()).decode(
                "utf-8",
                errors="replace")
            if text:
                on_output(text)
            stream.read_bytes_async(
                65536,
                GLib.PRIORITY_DEFAULT,
                None,
                lambda source, next_result:
                    self._read_output(
                        source,
                        next_result,
                        on_output,
                        on_finished,
                        process))

    def _wait_finished(self, process, result, on_finished):
        try:
            process.wait_finish(result)
            if process.get_if_exited():
                code = process.get_exit_status()
            elif process.get_if_signaled():
                code = 128 + process.get_term_sig()
            else:
                code = -1
        except GLib.Error as exc:
            code = -1
            on_finished(code, str(exc))
            self.running = False
            return
        self.running = False
        on_finished(code, "")

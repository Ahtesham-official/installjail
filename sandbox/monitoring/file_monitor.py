"""Backward-compatible alias for FileSystemMonitor."""

from sandbox.monitoring.filesystem_monitor import FileSystemMonitor

FileMonitor = FileSystemMonitor

__all__ = ["FileMonitor", "FileSystemMonitor"]

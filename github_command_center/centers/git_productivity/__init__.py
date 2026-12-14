import importlib

__all__ = [
    "GitLogVisualizerCenter",
    "StashWorkbenchCenter",
    "WorktreeWorkbenchCenter",
    "CommitGraphFilterCenter",
    "StashConflictPreviewCenter",
]


def __getattr__(name):
    if name in __all__:
        module = importlib.import_module(".productivity", __package__)
        return getattr(module, name)
    raise AttributeError(name)

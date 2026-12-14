import importlib

__all__ = [
    "DeveloperToolboxCenter",
    "GitObjectQueryCenter",
    "DevQualityCenter",
    "CodeSearchCenter",
    "PatchSeriesCenter",
    "RepositoryMetricsCenter",
    "BuildCommandCenter",
    "DevArtifactCenter",
    "RefCompareCenter",
    "RevisionExplainCenter",
]

_TOOLS = ("DeveloperToolboxCenter", "GitObjectQueryCenter")


def __getattr__(name):
    if name in _TOOLS:
        module = importlib.import_module(".tools", __package__)
    elif name in __all__:
        module = importlib.import_module(".engineering", __package__)
    else:
        raise AttributeError(name)
    return getattr(module, name)

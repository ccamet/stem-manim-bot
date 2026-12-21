"""Hand-built, tested 3D scenes. Each module has META (topic info) and build(params)."""
import importlib
import pkgutil

def all_scenes():
    out = {}
    for m in pkgutil.iter_modules(__path__):
        if m.name.startswith("_"):
            continue
        mod = importlib.import_module(f"{__name__}.{m.name}")
        if hasattr(mod, "META") and hasattr(mod, "build"):
            out[mod.META["id"]] = mod
    return out

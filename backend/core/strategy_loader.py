from __future__ import annotations
import importlib.util, tempfile, os
from backend.core.qc_algorithm import QCAlgorithm


def load_algorithm_class(source_code: str) -> type[QCAlgorithm]:
    with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False, encoding="utf-8") as f:
        f.write(source_code)
        tmp_path = f.name

    try:
        spec = importlib.util.spec_from_file_location("user_strategy", tmp_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except SyntaxError as e:
        raise ValueError(f"Syntax error on line {e.lineno}: {e.msg}")
    except Exception as e:
        raise ValueError(f"Error loading strategy: {e}")
    finally:
        os.unlink(tmp_path)

    candidates = [
        obj for obj in vars(mod).values()
        if isinstance(obj, type) and issubclass(obj, QCAlgorithm) and obj is not QCAlgorithm
    ]
    if not candidates:
        raise ValueError("No class inheriting from QCAlgorithm found.")
    if len(candidates) > 1:
        raise ValueError(f"Multiple QCAlgorithm subclasses found: {[c.__name__ for c in candidates]}.")

    return candidates[0]

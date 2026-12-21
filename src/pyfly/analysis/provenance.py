"""Result files with a provenance header.

The first line of every CSV in ``results/`` is a comment with the commit and
the library versions that produced it.  Read the files with
``pd.read_csv(path, comment="#")``.
"""

import hashlib
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import scipy

_REPO = Path(__file__).resolve().parents[3]


def git_commit():
    """Short commit hash, with ``-dirty`` when tracked code has been changed."""
    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=_REPO, text=True, stderr=subprocess.DEVNULL).strip()
    try:
        commit = git("rev-parse", "--short", "HEAD")
        changed = git("status", "--porcelain", "-uno", "--", "src", "scripts")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{commit}-dirty" if changed else commit


def provenance_header(**info):
    """Comment line ``# provenance: key=value ...``; values without spaces."""
    items = {"commit": git_commit(), "numpy": np.__version__,
             "scipy": scipy.__version__, **info}
    return "# provenance: " + " ".join(f"{k}={v}" for k, v in items.items())


def write_csv(path, df, **info):
    """Write ``df`` with a provenance header and report the file.

    A file in ``results/<implement>/`` names its implement in the header.
    """
    path = Path(path)
    if path.parent.parent.name == "results":
        info = {"implement": path.parent.name, **info}
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        f.write(provenance_header(**info) + "\n")
        df.to_csv(f, index=False)
    print(f"written: {path} ({len(df)} rows)")


def read_csv(path):
    """Read a result file, skipping its provenance header."""
    return pd.read_csv(path, comment="#")


def read_info(path):
    """The ``key=value`` entries of a file's provenance header as a dict."""
    with open(path) as f:
        first = f.readline()
    if not first.startswith("# provenance:"):
        return {}
    return dict(item.split("=", 1) for item in first.split()[2:] if "=" in item)


def model_fingerprint():
    """Hash of the code that determines a simulated flight.

    Two results are comparable only if their fingerprints agree.
    """
    package = Path(__file__).resolve().parents[1]
    digest = hashlib.sha256()
    for folder in ("core", "implements", "optimization"):
        files = sorted(f for f in (package / folder).rglob("*.py")
                       if "studies" not in f.parts)
        if not files:
            raise FileNotFoundError(f"no model code in {package / folder}")
        for path in files:
            digest.update(path.read_bytes())
    return digest.hexdigest()[:10]

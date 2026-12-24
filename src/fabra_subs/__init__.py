"""fabra-subs: subtítols en català amb el model FABRA."""

__version__ = "0.4.0"

import os as _os

# Avisos de Hugging Face que espanten i no canvien res (enllaços simbòlics a Windows, hf_xet).
_os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
_os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

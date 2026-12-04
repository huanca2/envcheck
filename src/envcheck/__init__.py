"""envcheck: make sure your .env matches .env.example."""

from .checker import Report, compare
from .parser import EnvFile, EnvParseError, parse_file, parse_string

__version__ = "0.1.0"

__all__ = [
    "EnvFile",
    "EnvParseError",
    "Report",
    "compare",
    "parse_file",
    "parse_string",
    "__version__",
]

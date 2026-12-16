"""a11yscope: an accessibility checker for web pages."""

from .api import check_html, check_source
from .rules import RULES, rule_list

__version__ = "0.1.0"
__all__ = ["RULES", "__version__", "check_html", "check_source", "rule_list"]

"""Pure-Python fallback for dbt_extractor.

Used when dbt_extractor (a Rust extension) is not available, e.g. in Pyodide/PyScript.
Handles the subset of Jinja expressions used by dbt's static analysis:
  - ref('name'), ref('pkg', 'name'), ref('name', version=N)
  - source('source_name', 'table_name')
  - config(key=value, ...)
"""

import re
from typing import Any, Dict, List, Tuple, Union


class ExtractionError(Exception):
    pass


_STRING_LITERAL = r"""['"]([^'"]*?)['"]"""

_REF_RE = re.compile(
    r"""ref\(\s*"""
    + _STRING_LITERAL
    + r"""(?:\s*,\s*"""
    + _STRING_LITERAL
    + r""")?\s*"""
    + r"""(?:,\s*(?:version|v)\s*=\s*(\d+)\s*)?"""
    + r"""\)"""
)

_SOURCE_RE = re.compile(
    r"""source\(\s*""" + _STRING_LITERAL + r"""\s*,\s*""" + _STRING_LITERAL + r"""\s*\)"""
)

_CONFIG_CALL_RE = re.compile(r"""config\(\s*(.*?)\s*\)""", re.DOTALL)

_CONFIG_KV_RE = re.compile(
    r"""(\w+)\s*=\s*(?:"""
    + _STRING_LITERAL
    + r"""|(\d+)"""
    + r"""|(True|False|None)"""
    + r"""|(\w+))"""
)


def py_extract_from_source(source: str) -> Dict[str, List[Any]]:
    """Pure-Python reimplementation of dbt_extractor.py_extract_from_source."""
    result: Dict[str, List[Any]] = {"refs": [], "sources": [], "configs": []}

    for m in _REF_RE.finditer(source):
        first, second, version_str = m.groups()
        if second:
            ref_dict: Dict[str, Any] = {"name": second, "package": first}
        else:
            ref_dict = {"name": first, "package": None}
        ref_dict["version"] = int(version_str) if version_str else None
        result["refs"].append(ref_dict)

    for m in _SOURCE_RE.finditer(source):
        result["sources"].append((m.group(1), m.group(2)))

    for m in _CONFIG_CALL_RE.finditer(source):
        config_body = m.group(1)
        for kv in _CONFIG_KV_RE.finditer(config_body):
            key = kv.group(1)
            str_val, int_val, bool_val, ident_val = kv.group(2), kv.group(3), kv.group(4), kv.group(5)
            if str_val is not None:
                value: Any = str_val
            elif int_val is not None:
                value = int(int_val)
            elif bool_val is not None:
                value = {"True": True, "False": False, "None": None}[bool_val]
            elif ident_val is not None:
                value = ident_val
            else:
                continue
            result["configs"].append((key, value))

    return result

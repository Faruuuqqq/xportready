"""Structural citation checks; not semantic faithfulness verification."""
import re

SOURCE_ID=re.compile(r"[A-Z]+-[A-Z]+-\d+")
BRACKET=re.compile(r"\[([^\[\]\n]+)\]")

def validate(answer,allowed_ids):
    if not isinstance(answer,str) or not answer.strip():
        return "empty"
    allowed=set(allowed_ids)
    refs=set()
    for raw in BRACKET.findall(answer):
        value=raw.strip()
        if SOURCE_ID.fullmatch(value):
            refs.add(value)
        elif re.search(r"[A-Za-z]+-[A-Za-z]+-",value):
            return "invalid_reference"
    if not refs:return "missing"
    if not refs<=allowed:return "unknown_reference"
    # Each nonempty paragraph must cite evidence. A single paragraph can still
    # contain unsupported claims; do not call this a factuality guarantee.
    for para in re.split(r"\n\s*\n",answer.strip()):
        if para.strip() and not any(v.strip() in allowed for v in BRACKET.findall(para)):
            return "uncited_paragraph"
    return "valid"

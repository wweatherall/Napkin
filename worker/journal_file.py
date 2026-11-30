"""Reading a model's journal without FreeCAD (A44, H249): plain python3 can import this (drawing.py does).

The journal lives in the .FCStd's Document.xml Meta as `NapkinJournal`; a legacy `<model>.napkin.json` beside it
is read too (tools/UPDATE_OLD_FILES.py folds it in, A44). Entry points: read_journal, validate_journal, JOURNAL_FORMAT."""
import json
import xml.etree.ElementTree as ET
import zipfile

JOURNAL_FORMAT = "napkin-journal/0.1"


def validate_journal(j, require_sha=False):
    """The journal dict if it is one Napkin wrote (its format, and a file_sha256 when require_sha), else None."""
    if not isinstance(j, dict) or j.get("format") != JOURNAL_FORMAT:
        return None
    if require_sha and not j.get("file_sha256"):
        return None
    return j


def read_journal(path):
    """Read the journal from a .FCStd's NapkinJournal Meta, or from a legacy .napkin.json file."""
    if path.lower().endswith(".fcstd"):
        try:
            with zipfile.ZipFile(path) as z:
                root = ET.fromstring(z.read("Document.xml"))
            meta = {item.get("key"): item.get("value")
                    for item in root.findall("./Properties/Property[@name='Meta']/Map/Item")}
            raw = meta.get("NapkinJournal")
            if not raw:
                return None
            return validate_journal(json.loads(raw), require_sha=False)
        except (OSError, KeyError, ValueError, zipfile.BadZipFile, ET.ParseError):
            return None
    try:
        with open(path) as f:
            j = json.load(f)
    except (OSError, ValueError):
        return None
    return validate_journal(j, require_sha=True)

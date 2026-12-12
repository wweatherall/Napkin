"""Runs inside freecadcmd (compare.py starts it): wrap the methods in COMPARE_METHODS so every call appends the whole
document, each object's every property, to COMPARE_OUT; then run the test script named in COMPARE_SCRIPT."""
import importlib
import json
import os
import re
import runpy
import sys

ROOT = os.environ["COMPARE_ROOT"]
sys.path.insert(0, os.path.join(ROOT, "worker"))
sys.dont_write_bytecode = True


def value(v):
    if hasattr(v, "ShapeType") or type(v).__name__ == "Shape":
        if v.isNull():
            return "null shape"
        b = v.BoundBox
        return [v.ShapeType, len(v.Solids), len(v.Faces), round(v.Volume, 2),
                *(round(x, 3) for x in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax))]
    if hasattr(v, "TypeId") and hasattr(v, "Name"):
        return "@" + v.Name
    if isinstance(v, (list, tuple)):
        return [value(x) for x in v]
    return re.sub(r"0x[0-9a-fA-F]+", "0x", repr(v)).replace(ROOT, "ROOT")


def document(doc):
    objects = {}
    for o in doc.Objects:
        entry = objects[o.Name] = {"TypeId": o.TypeId}
        for p in sorted(set(o.PropertiesList) - {"Uid"}):   # a Part's Uid is random
            try:
                entry[p] = value(getattr(o, p))
            except Exception as e:
                entry[p] = "unreadable: " + type(e).__name__
    return objects


def wrap(path):
    module, cls, name = path.split(".")
    owner = getattr(importlib.import_module(module), cls)
    original = getattr(owner, name)

    def run(self, op, *args, **kw):
        record = {"method": name, "op": value(op)}
        try:
            result = original(self, op, *args, **kw)
            record["result"] = value(result)
            return result
        except Exception as e:
            record["raised"] = f"{type(e).__name__}: {e}"
            raise
        finally:
            record["objects"] = document(self.doc)
            with open(os.environ["COMPARE_OUT"], "a") as f:
                f.write(json.dumps(record) + "\n")
    setattr(owner, name, run)


for method in os.environ["COMPARE_METHODS"].split(","):
    wrap(method)
script = os.environ["COMPARE_SCRIPT"]
sys.argv = [script, *(["--", *json.loads(os.environ["COMPARE_ARGS"])])]
try:
    runpy.run_path(script, run_name="__main__")
finally:
    sys.stdout.flush()

import hashlib
import json
import os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from length_input import ALLOWED_WORDS, ANGLE_WORDS, DEFAULT_UNITS, UNIT_SYMBOLS, evaluate, handle
from common import SNAP_GAP, TOL
from op_contracts import collect_contracts
from polygon import CONTRACT, MAX_SIDES, MIN_SIDES
from serve import worker_files, worker_identity
from session import UNIT_SPECS, parse_units
from shared_facts import FACTS as facts
assert TOL == facts["geometry_tolerance_mm"]
assert SNAP_GAP == facts["region_snap_gap_mm"]
limits = facts["polygon_sides"]
assert (MIN_SIDES, MAX_SIDES) == (limits["min"], limits["max"])
assert CONTRACT == collect_contracts()["polygon"]
assert all(CONTRACT["fields"]["sides"][key] == value for key, value in limits.items())
assert DEFAULT_UNITS == facts["length_units_mm"].keys()
assert UNIT_SYMBOLS == facts["length_unit_symbols"]
assert ALLOWED_WORDS == DEFAULT_UNITS | set(facts["length_functions"]) | set(facts["length_constants"]) | ANGLE_WORDS
specs = {f"{info['id']}:{precision}" for info in facts["display_formats"] for precision in info["precisions"]}
assert UNIT_SPECS == specs and all(parse_units(spec) == spec for spec in specs)
worker_dir = Path(__file__).resolve().parent
scripts = b"".join((worker_dir / name).read_bytes() for name in worker_files())
assert worker_identity() == hashlib.md5(scripts).hexdigest()
print("PASS worker uses the shared facts for formats, length vocabulary, polygon bounds and geometry tolerance")
passed = 1
for text, expected in [('19',19), ('3/4"',19.05), ('1 1/2"',38.1), ('1\'6"',457.2), ('1in + 5mm',30.4), ('(24in - 2*19mm)/3',190.5333333333333), ('+5',5), ('2 * 19mm',38), ('-12',-12), ('-1ft 6in',-457.2), ('1-1/2\"',12.7), ("1'-6\"",152.4), ("1' 6 1/2\"",469.9), ('19-3',16), ('1in-5mm',20.4)]:
    print("CASE", text, flush=True)
    value = evaluate(text)
    assert abs(value-expected)<1e-8, (text,value,expected)
    passed += 1
for text in ['1/0','3kg','2mm * 3mm','Probe.Length','', '3//4']:
    try: evaluate(text)
    except Exception: passed += 1
    else: raise AssertionError(text)
assert abs(evaluate('3/4','in')-19.05)<1e-8
assert handle({'cmd': 'length', 'request_id': 7, 'texts': ['2in', '1 + 2'], 'default_unit': 'mm'}) == {
    'cmd': 'length', 'request_id': 7, 'ok': True, 'values': [50.8, 3.0],
}
for dashed in (False, True):
    reply = handle({'cmd': 'length', 'texts': ['56-5/16"', '56 1/2-5/16'],
                    'default_unit': 'in', 'dashed_fractions': dashed})
    expected = [(56 + (5/16 if dashed else -5/16)) * 25.4, (56.5 - 5/16) * 25.4]
    assert reply['ok'] and all(abs(got - want) < 1e-8 for got, want in zip(reply['values'], expected)), reply
    passed += 1
reply = handle({'cmd': 'length', 'texts': ['24 - 1/2', '24-1/2'], 'default_unit': 'in', 'dashed_fractions': True, 'spaced_dashes': True})
assert reply['ok'] and all(abs(got - 24.5 * 25.4) < 1e-8 for got in reply['values']), reply   # I143: spaced ones join too
passed += 1
err_resp = handle({'cmd': 'length', 'request_id': 8, 'texts': ['1/0']})
assert err_resp['cmd'] == 'length' and err_resp['request_id'] == 8 and err_resp['ok'] is False and 'error' in err_resp
assert handle({'cmd': 'length', 'texts': ['10']})['request_id'] is None
passed += 3
# FreeCAD still gives the answers in tests/length_cases.json (the table viewport/test_units.gd holds the local
# evaluator to). If this fails after a FreeCAD update, rerun tools/length_cases.py and check test_units.gd.
table = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tests', 'length_cases.json')))
changed = []
for case in table['cases']:
    du = case.get('default_unit', 'mm')
    try: got = evaluate(case['text'], du, case.get('dashed_fractions', False), case.get('spaced_dashes', False))
    except Exception: got = None
    want = case['mm']
    if (got is None) != (want is None) or (got is not None and abs(got - want) > 1e-9 * max(1.0, abs(want))):
        changed.append((case['text'], du, case.get('dashed_fractions', False), case.get('spaced_dashes', False), got, want))
assert not changed, changed[:10]
passed += 1
print('LENGTH TESTS: %d passed, 0 failed (FreeCAD matches all %d table cases)' % (passed+1, len(table['cases'])))

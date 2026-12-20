"""convert_linear_to_point on a row of a rail attached to one post and fitted to another (99_piece_every_copy's BASE):
an off-axis move of a member used to zero the Body's placement and break the row."""
from lib import *
import sys; sys.path.insert(0, os.environ["H675_WORKER"] + "/scenario")
RAILS = ["pe_rail0", "pe_rail1", "pe_rail2", "pe_rail3"]
BASE = [
    rect("pe_ra", (5000, 5000, 0), (50, 50)),
    {"id": "pe_a", "type": "new_board", "target": {"rect": "pe_ra"}, "distance": 900, "body": "pe_postA"},
    rect("pe_rb", (5500, 5000, 0), (50, 50)),
    {"id": "pe_b", "type": "new_board", "target": {"rect": "pe_rb"}, "distance": 900, "body": "pe_postB"},
    on_rect("pe_rr", "pe_postA", (1, 0, 0), (5050, 5000, 900), (50, 150), corner=(0, -150)),
    {"id": "pe_rail", "type": "new_board", "target": {"rect": "pe_rr"}, "distance": 300, "body": RAILS[0],
     "support": "pe_postA", "fit": {"target_body": "pe_postB", "fit_mode": 0,
                                    "face": {"normal": [-1, 0, 0], "point": [5500, 5000, 900]}}},
    {"id": "pe_row", "type": "move", "targets": [RAILS[0]], "vector": [0, 0, -600], "copy": True, "count": 3,
     "divide": True, "new_ids": RAILS[1:]},
]
sync(BASE, "row"); boxes()
for who in (RAILS[2], RAILS[0]):
    mv = [{"id": "mv", "type": "move", "targets": [who], "vector": [0, 80, 0], "detach": True}]
    sync(BASE + mv, f"{who} off-axis (y 80)"); boxes()
    cnt = [{"id": "cnt", "type": "array_number", "body": RAILS[0], "row": "pe_row", "number": 5, "new_ids": ["pe_rail4"]}]
    sync(BASE + mv + cnt, "then five"); boxes()
os._exit(0)

import os, sys
sys.path.insert(0, os.path.join(os.environ["H675_WORKER"], "..", "probes", "H675-array-edits"))
from lib import *
base=[rect("r1",(0,0,0),(100,50)),{"id":"nb1","type":"new_board","target":{"rect":"r1"},"distance":18,"body":"b1"},
      {"id":"cp","type":"move","targets":["b1"],"vector":[0,200,0],"copy":True,"new_ids":["b2"]},
      {"id":"row","type":"move","targets":["b2"],"vector":[450,0,0],"copy":True,"count":3,"divide":True,"new_ids":["b3","b4","b5"]}]
sync(base,"linked row"); m=S.model
say({b:m.board(m.body(b)).kind for b in m.bodies()})
mv=[{"id":"c","type":"move","targets":["b3"],"vector":[0,100,0],"copy":True,"count":2,"detach":True,"new_ids":["c1","c2"]}]
sync(base+mv,"copy b3 x2"); boxes()
mv2=[{"id":"mv","type":"move","targets":["c1"],"vector":[25,0,0],"detach":True,"selection":True}]
sync(base+mv+mv2,"c1 moves along"); boxes(["c1","b3"])
u=[{"id":"u","type":"make_unique","targets":["c2"]}]
sync(base+mv+u,"unique c2"); boxes(["c2"])
rm=[{"id":"d","type":"delete","targets":["b3"]}]
sync(base+mv+rm,"delete source member"); boxes()
os._exit(0)

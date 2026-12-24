# usage: off_steps.sh <repo> <drive.py> <outdir>
export DRIVE_DIR=$3
rm -rf "$3"; python3 $2 start 1400x900 >$3.log 2>&1
s(){ echo "### $*" >>$3.log; }
d(){ echo "### $*" >>$OUT; python3 $DR do "$@" 2>&1 | sed "s#$DRIVE_DIR##; s/([0-9]* ms)//; s/round trip [0-9]* ms//" >>$OUT; }
OUT=$3.log; DR=$2
d "menu"
d "key escape" "key space" "key r" "click 640 640" "move 820 620" 'type 300,200\n'
d "key p" "click 740 610" "move 740 560" 'type 100\n' "key shift+z"
d "key space" "click 700 450" "key m" "move 800 450" "key up" "shot"
d "key right" "key alt" 'type 400\n'
d 'type x5\n'
d "key x" "key h" "key shift+h" "key escape" "key shift+z"
d "key q" "key up" "shot"
d "key a" "key a" "key l" "key l" "key f" "key f" "key c" "key t" "shot"
d "key w" "key s" "key d" "key e" "shot"
d "key g" "key b" "key v" "key z" "key j" "shot"
d "key b" "key g" "key space" "click 700 450 right" "shot"
d "key escape" "key r" "key up" "key r" "key tab" "shot"
d "key escape" "key space" "menu Tools > Solid Tools > Trim"
d "keydown w" "wait 0.3" "keyup w" "keydown shift" "keydown d" "wait 0.3" "keyup d" "keyup shift" "shot"
d "key t" "click 700 500" "move 760 420" "key left" 'type 40\n'
d "type x3\n" "key escape" "key cmd+z" "key cmd+z" "key cmd+shift+z"
python3 $2 stop

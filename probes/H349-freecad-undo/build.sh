#!/bin/zsh
# Rebuild the headless FreeCAD with the patch (H349). Needs: brew install ninja qtbase qttools xerces-c yaml-cpp icu4c fmt nlohmann-json pybind11 llvm
S=/Users/Will/fc-scratch; L=/opt/homebrew/opt/llvm/bin
[ -d $S/src ] || git clone --depth 1 https://github.com/FreeCAD/FreeCAD.git $S/src
cd $S/src && git apply --check "${0:A:h}/undo-stack-size.patch" 2>/dev/null && git apply "${0:A:h}/undo-stack-size.patch"
F=(); for m in FEM ADDONMGR BIM DRAFT HELP IMPORT INSPECTION MATERIAL MESH MESH_PART FLAT_MESH OPENSCAD PART PART_DESIGN CAM ASSEMBLY PLOT POINTS REVERSEENGINEERING ROBOT SHOW SKETCHER SPREADSHEET START MEASURE TECHDRAW TUX WEB SURFACE; do F+=("-DBUILD_$m=OFF"); done
cmake -S $S/src -B $S/build -G Ninja -DCMAKE_C_COMPILER=$L/clang -DCMAKE_CXX_COMPILER=$L/clang++ -DCMAKE_BUILD_TYPE=Release -DBUILD_GUI=OFF "${F[@]}" -DBUILD_TEST=ON -DENABLE_DEVELOPER_TESTS=OFF -DFREECAD_USE_PCH=OFF -DFREECAD_USE_PCL=OFF -DBUILD_FEM_NETGEN=OFF -DPython3_EXECUTABLE=/opt/homebrew/opt/python@3.12/bin/python3.12 -DCMAKE_PREFIX_PATH="/opt/homebrew;/opt/homebrew/opt/qtbase;$(ls -d /opt/homebrew/opt/icu4c* | tail -1)"
cmake --build $S/build -j8
# tests (isolated config), and the 50-step check:
$S/build/bin/FreeCADCmd -u $S/u.cfg -s $S/s.cfg -t TestDocument
$S/build/bin/FreeCADCmd -u $S/u.cfg -s $S/s.cfg -c "exec(open('${0:A:h}/fifty.py').read())"

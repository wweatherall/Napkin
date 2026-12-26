// The Web Worker's first lines (put beside FreeCAD's worker.js as freecad/start.js). FreeCAD is built without JSPI, but
// CPython's loader takes a path that needs it wherever the browser has it (Chrome): "resolveGlobalSymbol is not defined".
delete WebAssembly.promising;
delete WebAssembly.Suspending;
importScripts("worker.js");

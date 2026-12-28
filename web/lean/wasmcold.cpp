// wasmcold: loads a big WebAssembly program's rarely used functions only when one is first called.
//   wasmcold count  in.wasm out.wasm               each function marks itself in a second memory ("cold.used") when it runs
//   wasmcold split  in.wasm used.bin outdir nodes  writes main.wasm, main.data and cold-<n>.wasm
// Nothing is removed. A function no profile saw becomes a stub in main.wasm that asks "cold"."load" for its piece and
// calls on. Pieces are cut along link order (about `nodes` expressions each), so one library's functions stay together.
// The static data leaves main.wasm too: a browser keeps a module's bytes for as long as it runs, data included.
#include "ir/element-utils.h"
#include "ir/iteration.h"
#include "ir/module-utils.h"
#include "ir/utils.h"
#include "wasm-builder.h"
#include "wasm-io.h"
#include "wasm-traversal.h"
#include <cstdio>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <unordered_map>
#include <unordered_set>
using namespace wasm;

static void write(Module& m, const std::string& path) {
  PassOptions o; ModuleWriter w(o); w.setBinary(true); w.setDebugInfo(false); w.write(m, path);
}
struct Refs : PostWalker<Refs> {
  std::vector<Name> calls; std::vector<Name> globals; std::vector<Name> tags; size_t nodes = 0; bool refs = false;
  void visitCall(Call* c) { calls.push_back(c->target); }
  void visitRefFunc(RefFunc*) { refs = true; }
  void visitGlobalGet(GlobalGet* g) { globals.push_back(g->name); }
  void visitGlobalSet(GlobalSet* g) { globals.push_back(g->name); }
  void visitThrow(Throw* t) { tags.push_back(t->tag); }
  void visitTry(Try* t) { for (auto n : t->catchTags) tags.push_back(n); }
  void visitTryTable(TryTable* t) { for (auto n : t->catchTags) if (n.is()) tags.push_back(n); }
};
int main(int argc, char** argv) {
  std::string mode = argv[1];
  Module in;
  // what iPhones from iOS 16.4 on can read: with the newer ones switched on, Binaryen writes forms they can't
  in.features = FeatureSet::MVP | FeatureSet::MutableGlobals | FeatureSet::TruncSat | FeatureSet::SIMD | FeatureSet::BulkMemory | FeatureSet::BulkMemoryOpt |
    FeatureSet::SignExt | FeatureSet::ExceptionHandling | FeatureSet::ReferenceTypes | FeatureSet::CallIndirectOverlong | FeatureSet::Multivalue;
  if (mode == "count") in.features = in.features | FeatureSet::MultiMemory;
  { ModuleReader r; r.read(argv[2], in); }
  std::vector<Function*> defs;
  for (auto& f : in.functions) if (!f->imported()) defs.push_back(f.get());
  Builder b(in);
  if (mode == "count") {
    auto mem = Builder::makeMemory("cold_used", (defs.size() + 65535) / 65536, (defs.size() + 65535) / 65536);
    in.addMemory(std::move(mem));
    in.addExport(Builder::makeExport("cold.used", "cold_used", ExternalKind::Memory));
    for (size_t i = 0; i < defs.size(); i++)
      defs[i]->body = b.makeSequence(b.makeStore(1, 0, 1, b.makeConst(int32_t(i)), b.makeConst(int32_t(1)), Type::i32, "cold_used"), defs[i]->body);
    for (auto* f : defs) ReFinalize().walkFunctionInModule(f, &in);
    write(in, argv[3]);
    printf("%zu functions\n", defs.size());
    return 0;
  }
  std::vector<char> used; { std::ifstream s(argv[3], std::ios::binary); used.assign(std::istreambuf_iterator<char>(s), {}); }
  std::string out = argv[4]; size_t pieceNodes = atol(argv[5]);
  if (used.size() > defs.size()) { puts("the record is of another build"); return 1; }
  used.resize(defs.size());
  const int HOT = -1, JS = -2;
  std::unordered_map<Name, int> where; std::unordered_map<Name, Refs> refs;
  for (auto& f : in.functions) if (f->imported()) where[f->name] = JS;
  // used.bin: 0 never seen, 1 used in play, 2 used only while starting up. Start-up pieces come first.
  int piece = 0; size_t inPiece = 0, nHot = 0, nTiny = 0, hotNodes = 0, coldNodes = 0;
  std::vector<std::vector<Function*>> pieces(1);
  for (size_t i = 0; i < defs.size(); i++) {
    auto* f = defs[i]; Refs r; r.walkFunctionInModule(f, &in); r.nodes = Measurer::measure(f->body); refs.emplace(f->name, std::move(r));
  }
  int boot = 0; size_t nBoot = 0, bootNodes = 0;
  for (int pass = 0; pass < 2; pass++) {              // 0: start-up pieces, 1: the rest
    for (size_t i = 0; i < defs.size(); i++) {
      auto* f = defs[i]; auto& r = refs[f->name]; size_t n = r.nodes;
      if (used[i] == 1 || n <= 8 || r.refs) { if (pass == 0) { where[f->name] = HOT; used[i] == 1 ? nHot++ : nTiny++; hotNodes += n; } continue; }
      if ((used[i] == 2) != (pass == 0)) continue;
      if (inPiece > pieceNodes) { piece++; inPiece = 0; pieces.emplace_back(); }
      where[f->name] = piece; pieces[piece].push_back(f); inPiece += n;
      if (pass == 0) { nBoot++; bootNodes += n; } else coldNodes += n;
    }
    if (pass == 0 && nBoot) { boot = piece + 1; piece++; inPiece = 0; pieces.emplace_back(); }
  }
  assert(in.tables.size() == 1 && in.memories.size() == 1 && !in.start.is());
  auto* table = in.tables[0].get(); auto* memory = in.memories[0].get();
  std::unordered_map<Name, std::vector<uint32_t>> slots;
  for (auto& s : in.elementSegments) {
    assert(s->table == table->name); auto* c = s->offset->cast<Const>(); uint32_t at = c->value.geti32();
    for (auto* e : s->data) { if (auto* rf = e->dynCast<RefFunc>()) slots[rf->func].push_back(at); at++; }
  }
  uint32_t base = table->initial; std::vector<Name> added;
  auto slot = [&](Name n) { auto& v = slots[n]; if (v.empty()) { v.push_back(base + added.size()); added.push_back(n); } return v[0]; };
  // who needs a way in through the table
  std::unordered_set<Name> stubbed;
  for (auto* f : defs) { int me = where[f->name]; for (auto t : refs[f->name].calls) { int it = where[t]; if (it == JS || it == me) continue; slot(t); if (it >= 0) stubbed.insert(t); } }
  for (auto& [n, v] : slots) if (where[n] >= 0) stubbed.insert(n);
  for (auto& e : in.exports) if (e->kind == ExternalKind::Function) { Name n = *e->getInternalName(); if (where[n] >= 0) { slot(n); stubbed.insert(n); } }
  uint32_t total = base + added.size();
  // hot functions called by hot functions only need no slot: slot() above skips it == me, and HOT == HOT
  auto offs = [&](std::vector<std::unique_ptr<DataSegment>>& segs) {
    std::ofstream d(out + "/main.data", std::ios::binary); uint32_t n = 0; std::vector<uint32_t> head;
    for (auto& s : segs) { assert(!s->isPassive); head.push_back(s->offset->cast<Const>()->value.geti32()); head.push_back(s->data.size()); n++; }
    uint32_t bb = boot; d.write((char*)&bb, 4); d.write((char*)&n, 4); d.write((char*)head.data(), head.size() * 4); for (auto& s : segs) d.write(s->data.data(), s->data.size());
  };
  for (size_t p = 0; p < pieces.size(); p++) {
    Module m; m.features = in.features; Builder mb(m);
    auto mm = ModuleUtils::copyMemory(memory, m); mm->module = "main"; mm->base = "cold.memory";
    auto tt = ModuleUtils::copyTable(table, m); tt->module = "main"; tt->base = "cold.table"; tt->initial = total; if (tt->hasMax()) tt->max = total;
    std::set<Name> gs, ts, js;
    for (auto* f : pieces[p]) { auto& r = refs[f->name]; for (auto n : r.globals) gs.insert(n); for (auto n : r.tags) ts.insert(n); for (auto n : r.calls) if (where[n] == JS) js.insert(n); }
    for (auto n : gs) { auto* g = ModuleUtils::copyGlobal(in.getGlobal(n), m); g->module = "main"; g->base = std::string("cold.g") + n.toString(); g->init = nullptr; }
    for (auto n : ts) { auto* t = ModuleUtils::copyTag(in.getTag(n), m); t->module = "main"; t->base = std::string("cold.t") + n.toString(); }
    for (auto n : js) ModuleUtils::copyFunction(in.getFunction(n), m);
    std::vector<Function*> mine; for (auto* f : pieces[p]) mine.push_back(ModuleUtils::copyFunction(f, m));
    struct Fix : PostWalker<Fix> {
      std::unordered_map<Name, int>* where; int me; std::function<uint32_t(Name)> slot; Module* in; Name table;
      void visitCall(Call* c) { int it = (*where)[c->target]; if (it == JS || it == me) return;
        Builder b(*getModule()); std::vector<Expression*> a(c->operands.begin(), c->operands.end());
        auto* n = b.makeCallIndirect(table, b.makeConst(int32_t(slot(c->target))), a, in->getFunction(c->target)->type, c->isReturn); replaceCurrent(n); }
    };
    for (auto* f : mine) { Fix x; x.where = &where; x.me = p; x.slot = slot; x.in = &in; x.table = table->name; x.walkFunctionInModule(f, &m); }
    std::map<uint32_t, Name> puts_; for (auto* f : pieces[p]) if (slots.count(f->name)) for (auto s : slots[f->name]) puts_[s] = f->name;
    ElementSegment* run = nullptr; uint32_t next = 0; int k = 0;
    for (auto& [s, n] : puts_) {
      if (!run || s != next) { auto e = Builder::makeElementSegment(Name("e" + std::to_string(k++)), table->name, mb.makeConst(int32_t(s)), Type(HeapType::func, Nullable)); run = m.addElementSegment(std::move(e)); }
      run->data.push_back(mb.makeRefFunc(n, m.getFunction(n)->type)); next = s + 1;
    }
    write(m, out + "/cold-" + std::to_string(p) + ".wasm");
  }
  offs(in.dataSegments); in.removeDataSegments([](DataSegment*) { return true; });
  // main: stubs
  auto load = Builder::makeFunction("cold_load", Signature(Type::i32, Type::none), {}); load->module = "cold"; load->base = "load"; 
  in.addFunction(std::move(load));
  for (auto& g : in.globals) in.addExport(Builder::makeExport(Name(std::string("cold.g") + g->name.toString()), g->name, ExternalKind::Global));
  for (auto& t : in.tags) in.addExport(Builder::makeExport(Name(std::string("cold.t") + t->name.toString()), t->name, ExternalKind::Tag));
  in.addExport(Builder::makeExport("cold.memory", memory->name, ExternalKind::Memory)); in.addExport(Builder::makeExport("cold.table", table->name, ExternalKind::Table));
  for (size_t p = 0; p < pieces.size(); p++) in.addGlobal(Builder::makeGlobal("cold_" + std::to_string(p), Type::i32, b.makeConst(int32_t(0)), Builder::Mutable));
  std::vector<Name> gone;
  for (size_t p = 0; p < pieces.size(); p++) for (auto* f : pieces[p]) {
    if (!stubbed.count(f->name)) { gone.push_back(f->name); continue; }
    Name flag("cold_" + std::to_string(p)); std::vector<Expression*> a; for (Index i = 0; i < f->getNumParams(); i++) a.push_back(b.makeLocalGet(i, f->getLocalType(i)));
    f->vars.clear(); f->body = b.makeSequence(b.makeIf(b.makeUnary(EqZInt32, b.makeGlobalGet(flag, Type::i32)), b.makeSequence(b.makeCall("cold_load", {b.makeConst(int32_t(p))}, Type::none), b.makeGlobalSet(flag, b.makeConst(int32_t(1))))),
      b.makeCallIndirect(table->name, b.makeConst(int32_t(slots[f->name][0])), a, f->type));
  }
  { std::unordered_set<Name> g(gone.begin(), gone.end()); in.removeFunctions([&](Function* f) { return g.count(f->name) > 0; }); }
  if (!added.empty()) { auto e = Builder::makeElementSegment("cold_slots", table->name, b.makeConst(int32_t(base)), Type(HeapType::func, Nullable)); for (auto n : added) e->data.push_back(b.makeRefFunc(n, in.getFunction(n)->type)); in.addElementSegment(std::move(e)); }
  table->initial = total; if (table->hasMax()) table->max = total;
  // cold.drop(): the table gets its stubs back in place of the start-up pieces' functions, so the browser can free those pieces
  { std::vector<Expression*> does; int k = 0;
    for (int p = 0; p < boot; p++) {
      std::map<uint32_t, Name> puts_; for (auto* f : pieces[p]) if (stubbed.count(f->name)) for (auto s : slots[f->name]) puts_[s] = f->name;
      auto e = Builder::makeElementSegment("drop_" + std::to_string(p), Name(), nullptr, Type(HeapType::func, Nullable)); Name en = e->name;
      for (auto& [s, n] : puts_) e->data.push_back(b.makeRefFunc(n, in.getFunction(n)->type));
      std::vector<std::pair<uint32_t, uint32_t>> runs; for (auto& [s, n] : puts_) { if (!runs.empty() && runs.back().first + runs.back().second == s) runs.back().second++; else runs.push_back({s, 1}); }
      in.addElementSegment(std::move(e)); uint32_t from = 0;
      for (auto& [s, n] : runs) {
        // emptied first: V8 keeps the old functions of a slot alive when it's only written over from an element segment
        does.push_back(b.makeTableFill(table->name, b.makeConst(int32_t(s)), b.makeRefNull(HeapType::nofunc), b.makeConst(int32_t(n))));
        does.push_back(b.makeTableInit(en, b.makeConst(int32_t(s)), b.makeConst(int32_t(from)), b.makeConst(int32_t(n)), table->name)); from += n; k++; }
      does.push_back(b.makeGlobalSet("cold_" + std::to_string(p), b.makeConst(int32_t(0))));
    }
    in.addFunction(Builder::makeFunction("cold_drop", Signature(Type::none, Type::none), {}, b.makeBlock(does)));
    in.addExport(Builder::makeExport("cold.drop", "cold_drop", ExternalKind::Function));
    printf("%zu functions only start up (%zu expressions) in %d pieces, dropped with %d table writes\n", nBoot, bootNodes, boot, k);
  }
  // cold.has(n): the page has put start-up piece n in already
  { std::vector<Expression*> does; for (int p = 0; p < boot; p++) does.push_back(b.makeGlobalSet("cold_" + std::to_string(p), b.makeConst(int32_t(1))));
    in.addFunction(Builder::makeFunction("cold_booted", Signature(Type::none, Type::none), {}, b.makeBlock(does)));
    in.addExport(Builder::makeExport("cold.booted", "cold_booted", ExternalKind::Function)); }
  write(in, out + "/main.wasm");
  printf("%zu functions: %zu used, %zu tiny, %zu cold (%zu stubs, %zu moved whole) in %zu pieces; expressions %zu stay, %zu moved; %zu table slots added\n", defs.size(), nHot, nTiny, defs.size() - nHot - nTiny, stubbed.size(), gone.size(), pieces.size(), hotNodes, coldNodes, added.size());
}

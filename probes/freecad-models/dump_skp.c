/* Dump detailed part hierarchy, transforms, and bounding boxes (in mm) from a SketchUp 2017 .skp file. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <math.h>
#include <stddef.h>

typedef int SUResult;
#define SU_ERROR_NONE 0
#define INCH_TO_MM 25.4

#define DEFINE_SU_REF(name) typedef struct { void *ptr; } name
DEFINE_SU_REF(SUStringRef);
DEFINE_SU_REF(SUModelRef);
DEFINE_SU_REF(SUEntitiesRef);
DEFINE_SU_REF(SUGroupRef);
DEFINE_SU_REF(SUComponentDefinitionRef);
DEFINE_SU_REF(SUComponentInstanceRef);
DEFINE_SU_REF(SUFaceRef);
DEFINE_SU_REF(SULayerRef);
DEFINE_SU_REF(SUDrawingElementRef);

struct SUPoint3D { double x, y, z; };
struct SUVector3D { double x, y, z; };
struct SUBoundingBox3D { struct SUPoint3D min_point, max_point; };
struct SUTransformation { double values[16]; };

void SUInitialize(void);
void SUTerminate(void);
SUResult SUStringCreate(SUStringRef *out);
SUResult SUStringRelease(SUStringRef *s);
SUResult SUStringGetUTF8(SUStringRef s, size_t len, char *out, size_t *copied);
SUResult SUModelCreateFromFile(SUModelRef *model, const char *path);
SUResult SUModelRelease(SUModelRef *model);
SUResult SUModelGetEntities(SUModelRef model, SUEntitiesRef *ents);
SUResult SUModelGetNumComponentDefinitions(SUModelRef model, size_t *count);
SUResult SUModelGetComponentDefinitions(SUModelRef model, size_t len, SUComponentDefinitionRef *defs, size_t *count);
SUResult SUEntitiesGetBoundingBox(SUEntitiesRef ents, struct SUBoundingBox3D *bb);
SUResult SUEntitiesGetNumFaces(SUEntitiesRef ents, size_t *count);
SUResult SUEntitiesGetNumGroups(SUEntitiesRef ents, size_t *count);
SUResult SUEntitiesGetGroups(SUEntitiesRef ents, size_t len, SUGroupRef *groups, size_t *count);
SUResult SUEntitiesGetNumInstances(SUEntitiesRef ents, size_t *count);
SUResult SUEntitiesGetInstances(SUEntitiesRef ents, size_t len, SUComponentInstanceRef *insts, size_t *count);
SUResult SUGroupGetTransform(SUGroupRef group, struct SUTransformation *t);
SUResult SUGroupGetEntities(SUGroupRef group, SUEntitiesRef *ents);
SUResult SUGroupGetName(SUGroupRef group, SUStringRef *name);
SUResult SUComponentInstanceGetTransform(SUComponentInstanceRef inst, struct SUTransformation *t);
SUResult SUComponentInstanceGetDefinition(SUComponentInstanceRef inst, SUComponentDefinitionRef *def);
SUResult SUComponentInstanceGetName(SUComponentInstanceRef inst, SUStringRef *name);
SUResult SUComponentDefinitionGetEntities(SUComponentDefinitionRef def, SUEntitiesRef *ents);
SUResult SUComponentDefinitionGetName(SUComponentDefinitionRef def, SUStringRef *name);
SUResult SUComponentDefinitionGetNumUsedInstances(SUComponentDefinitionRef def, size_t *count);
SUDrawingElementRef SUGroupToDrawingElement(SUGroupRef group);
SUDrawingElementRef SUComponentInstanceToDrawingElement(SUComponentInstanceRef inst);
SUResult SUDrawingElementGetLayer(SUDrawingElementRef elem, SULayerRef *layer);
SUResult SULayerGetName(SULayerRef layer, SUStringRef *name);

static void get_str(SUStringRef s, char *buf, size_t sz) {
    size_t out_len = 0;
    SUStringGetUTF8(s, sz, buf, &out_len);
    buf[out_len < sz ? out_len : sz - 1] = '\0';
}

static void get_layer_name(SUDrawingElementRef elem, char *buf, size_t sz) {
    buf[0] = '\0';
    SULayerRef layer = {NULL};
    if (SUDrawingElementGetLayer(elem, &layer) == SU_ERROR_NONE && layer.ptr) {
        SUStringRef s = {NULL}; SUStringCreate(&s);
        if (SULayerGetName(layer, &s) == SU_ERROR_NONE) get_str(s, buf, sz);
        SUStringRelease(&s);
    }
}

static void mat_mul(const double a[16], const double b[16], double out[16]) {
    for (int col = 0; col < 4; col++) {
        for (int row = 0; row < 4; row++) {
            double sum = 0.0;
            for (int k = 0; k < 4; k++) sum += a[k*4 + row] * b[col*4 + k];
            out[col*4 + row] = sum;
        }
    }
}

static void transform_bb(const struct SUBoundingBox3D *bb, const double m[16],
                         double mn[3], double mx[3]) {
    double xs[2] = {bb->min_point.x, bb->max_point.x};
    double ys[2] = {bb->min_point.y, bb->max_point.y};
    double zs[2] = {bb->min_point.z, bb->max_point.z};
    for (int i = 0; i < 3; i++) { mn[i] = 1e30; mx[i] = -1e30; }
    for (int ix = 0; ix < 2; ix++)
    for (int iy = 0; iy < 2; iy++)
    for (int iz = 0; iz < 2; iz++) {
        double px = m[0]*xs[ix] + m[4]*ys[iy] + m[8]*zs[iz] + m[12];
        double py = m[1]*xs[ix] + m[5]*ys[iy] + m[9]*zs[iz] + m[13];
        double pz = m[2]*xs[ix] + m[6]*ys[iy] + m[10]*zs[iz] + m[14];
        double p[3] = {px*INCH_TO_MM, py*INCH_TO_MM, pz*INCH_TO_MM};
        for (int k = 0; k < 3; k++) {
            if (p[k] < mn[k]) mn[k] = p[k];
            if (p[k] > mx[k]) mx[k] = p[k];
        }
    }
}

static void indent(int d) { for (int i = 0; i < d; i++) printf("  "); }

static void walk(SUEntitiesRef ents, const double parent_m[16], int depth, int max_depth) {
    if (depth > max_depth) return;

    size_t ng = 0;
    SUEntitiesGetNumGroups(ents, &ng);
    if (ng > 0) {
        SUGroupRef *gs = calloc(ng, sizeof(SUGroupRef));
        size_t got = 0;
        SUEntitiesGetGroups(ents, ng, gs, &got);
        for (size_t i = 0; i < got; i++) {
            struct SUTransformation t;
            double m[16];
            SUGroupGetTransform(gs[i], &t);
            mat_mul(parent_m, t.values, m);
            SUStringRef s = {NULL}; SUStringCreate(&s);
            SUGroupGetName(gs[i], &s);
            char name[128] = "", layer[64] = "";
            get_str(s, name, sizeof(name));
            SUStringRelease(&s);
            get_layer_name(SUGroupToDrawingElement(gs[i]), layer, sizeof(layer));

            SUEntitiesRef child = {NULL};
            SUGroupGetEntities(gs[i], &child);
            size_t nf = 0; SUEntitiesGetNumFaces(child, &nf);
            struct SUBoundingBox3D bb = {{0,0,0},{0,0,0}};
            SUEntitiesGetBoundingBox(child, &bb);
            double mn[3], mx[3];
            transform_bb(&bb, m, mn, mx);

            indent(depth);
            printf("GROUP '%s' [layer=%s] faces=%zu world_mm=[%.1f..%.1f, %.1f..%.1f, %.1f..%.1f] size=(%.1f, %.1f, %.1f)\n",
                   name[0] ? name : "(unnamed)", layer, nf,
                   mn[0], mx[0], mn[1], mx[1], mn[2], mx[2],
                   mx[0]-mn[0], mx[1]-mn[1], mx[2]-mn[2]);
            walk(child, m, depth + 1, max_depth);
        }
        free(gs);
    }

    size_t ni = 0;
    SUEntitiesGetNumInstances(ents, &ni);
    if (ni > 0) {
        SUComponentInstanceRef *insts = calloc(ni, sizeof(SUComponentInstanceRef));
        size_t got = 0;
        SUEntitiesGetInstances(ents, ni, insts, &got);
        for (size_t i = 0; i < got; i++) {
            struct SUTransformation t;
            double m[16];
            SUComponentInstanceGetTransform(insts[i], &t);
            mat_mul(parent_m, t.values, m);
            SUComponentDefinitionRef def = {NULL};
            SUComponentInstanceGetDefinition(insts[i], &def);
            char dname[128] = "", iname[128] = "", layer[64] = "";
            SUStringRef s = {NULL}; SUStringCreate(&s);
            SUComponentDefinitionGetName(def, &s);
            get_str(s, dname, sizeof(dname));
            SUStringRelease(&s);
            SUStringCreate(&s);
            SUComponentInstanceGetName(insts[i], &s);
            get_str(s, iname, sizeof(iname));
            SUStringRelease(&s);
            get_layer_name(SUComponentInstanceToDrawingElement(insts[i]), layer, sizeof(layer));

            SUEntitiesRef child = {NULL};
            SUComponentDefinitionGetEntities(def, &child);
            size_t nf = 0; SUEntitiesGetNumFaces(child, &nf);
            struct SUBoundingBox3D bb = {{0,0,0},{0,0,0}};
            SUEntitiesGetBoundingBox(child, &bb);
            double lsz[3] = {
                (bb.max_point.x - bb.min_point.x) * INCH_TO_MM,
                (bb.max_point.y - bb.min_point.y) * INCH_TO_MM,
                (bb.max_point.z - bb.min_point.z) * INCH_TO_MM
            };
            double mn[3], mx[3];
            transform_bb(&bb, m, mn, mx);
            double det = m[0]*(m[5]*m[10] - m[6]*m[9])
                       - m[4]*(m[1]*m[10] - m[2]*m[9])
                       + m[8]*(m[1]*m[6]  - m[2]*m[5]);

            indent(depth);
            printf("COMP '%s'%s%s [layer=%s] faces=%zu local_mm=(%.1f, %.1f, %.1f) world_mm=[%.1f..%.1f, %.1f..%.1f, %.1f..%.1f]%s\n",
                   dname, iname[0] ? " inst=" : "", iname, layer, nf,
                   lsz[0], lsz[1], lsz[2],
                   mn[0], mx[0], mn[1], mx[1], mn[2], mx[2],
                   det < -1e-6 ? " [MIRRORED]" : "");
            walk(child, m, depth + 1, max_depth);
        }
        free(insts);
    }
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <file.skp> [max_depth]\n", argv[0]);
        return 1;
    }
    int max_depth = argc >= 3 ? atoi(argv[2]) : 4;
    SUInitialize();
    SUModelRef model = {NULL};
    SUResult res = SUModelCreateFromFile(&model, argv[1]);
    if (res != SU_ERROR_NONE) {
        fprintf(stderr, "Failed to open %s (code %d)\n", argv[1], (int)res);
        SUTerminate();
        return 1;
    }

    printf("=== COMPONENT DEFINITIONS (used) ===\n");
    size_t nd = 0;
    SUModelGetNumComponentDefinitions(model, &nd);
    if (nd > 0) {
        SUComponentDefinitionRef *defs = calloc(nd, sizeof(SUComponentDefinitionRef));
        size_t got = 0;
        SUModelGetComponentDefinitions(model, nd, defs, &got);
        for (size_t i = 0; i < got; i++) {
            size_t used = 0;
            SUComponentDefinitionGetNumUsedInstances(defs[i], &used);
            if (used == 0) continue;
            SUStringRef s = {NULL}; SUStringCreate(&s);
            SUComponentDefinitionGetName(defs[i], &s);
            char name[128] = ""; get_str(s, name, sizeof(name));
            SUStringRelease(&s);
            SUEntitiesRef ents = {NULL};
            SUComponentDefinitionGetEntities(defs[i], &ents);
            size_t nf = 0; SUEntitiesGetNumFaces(ents, &nf);
            struct SUBoundingBox3D bb = {{0,0,0},{0,0,0}};
            SUEntitiesGetBoundingBox(ents, &bb);
            printf("  %-35s x%-3zu faces=%-4zu local_mm=(%.1f, %.1f, %.1f)\n",
                   name, used, nf,
                   (bb.max_point.x - bb.min_point.x) * INCH_TO_MM,
                   (bb.max_point.y - bb.min_point.y) * INCH_TO_MM,
                   (bb.max_point.z - bb.min_point.z) * INCH_TO_MM);
        }
        free(defs);
    }

    printf("\n=== INSTANCE TREE (max_depth=%d) ===\n", max_depth);
    SUEntitiesRef root = {NULL};
    SUModelGetEntities(model, &root);
    double ident[16] = {1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1};
    walk(root, ident, 0, max_depth);

    SUModelRelease(&model);
    SUTerminate();
    return 0;
}

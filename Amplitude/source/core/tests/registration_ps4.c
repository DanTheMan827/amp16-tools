/* Host test harness: same DataArray/DataNode layout as the PS4 engine, minimal parser. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <dirent.h>

#include "../src/registration.h"


/* ---- symbols ---- */
static char *symtab[4096]; static int nsym;
void game_Symbol(const char **out, const char *s) {
    for (int i = 0; i < nsym; i++) if (!strcmp(symtab[i], s)) { *out = symtab[i]; return; }
    symtab[nsym] = strdup(s); *out = symtab[nsym++];
}
DataArray *game_FindArray(DataArray *a, const char *sym, int fail) {
    for (int i = 0; i < a->size; i++) {
        DataNode *n = &a->nodes[i];
        if (n->type == 0x10) { DataArray *c = n->v.p; if (c->size && c->nodes[0].v.s == sym) return c; }
    }
    return 0;
}
/* ---- mini DTA parser ---- */
static const char *P;
static DataArray *newarr(void) { DataArray *a = calloc(1, sizeof *a); a->refs = 1; a->nodes = 0; return a; }
static void push(DataArray *a, DataNode n) { a->nodes = realloc(a->nodes, (a->size + 1) * sizeof n); a->nodes[a->size++] = n; }
static void ws(void) { for (;;) { while (*P == ' ' || *P == '\t' || *P == '\r' || *P == '\n') P++; if (*P == ';') { while (*P && *P != '\n') P++; continue; } break; } }
static DataArray *parse_list(char close) {
    DataArray *a = newarr();
    for (;;) {
        ws();
        if (!*P) { if (close) { fprintf(stderr, "unterminated\n"); exit(1); } return a; }
        if (*P == close) { P++; return a; }
        DataNode n = {0};
        if (*P == '(') { P++; n.type = 0x10; n.v.p = parse_list(')'); }
        else if (*P == '"' || *P == '\'') {
            char q = *P++; const char *s = P; while (*P && *P != q) P++;
            char *t = strndup(s, P - s); P++;
            if (q == '"') { n.type = 0x12; n.v.p = t; } else { n.type = 5; game_Symbol(&n.v.s, t); free(t); }
        } else {
            const char *s = P; while (*P && !strchr(" \t\r\n();\"", *P)) P++;
            char *t = strndup(s, P - s); char *e;
            long iv = strtol(t, &e, 10);
            if (*e == 0 && e != t) { n.type = 0; n.v.i = iv; }
            else { float fv = strtof(t, &e); if (*e == 0 && e != t) { n.type = 1; n.v.i = 0; n.v.f = fv; } else { n.type = 5; game_Symbol(&n.v.s, t); } }
            free(t);
        }
        push(a, n);
    }
}
DataArray **game_DataReadString(DataArray **out, const char *text) { P = text; *out = parse_list(0); return out; }
const char *game_NodeStr(DataNode *n, DataArray *o) { return n->v.s; }
static void freearr(DataArray *a);
void game_DataArrayDtor(DataArray *a) {
    for (int i = 0; i < a->size; i++) {
        if (a->nodes[i].type == 0x10) { DataArray *c = a->nodes[i].v.p; if (--c->refs == 0) { game_DataArrayDtor(c); free(c); } }
        else if (a->nodes[i].type == 0x12) free(a->nodes[i].v.p);
    }
    free(a->nodes);
}
void game_PoolFree(size_t sz, void *p, const char *name) { free(p); }
static DataArray *config_root;
DataArray *game_SystemConfig(void) { return config_root; }
void *game_Alloc(size_t sz, const char *name, int f) { return malloc(sz); }
void game_Free(size_t sz, void *p, const char *name) { free(p); }
/* ---- fs: map /app0 -> $APP0 ---- */
static char *map(const char *p) { static char b[1024]; snprintf(b, sizeof b, "%s%s", getenv("APP0"), p + 5); return b; }
static int directory = -1;
int sceKernelOpen(const char *p,int flags,int mode) {
    if (!strcmp(p,AMP_SONG_DIR)) {
        if(flags!=0x20000 || directory!=-1)abort();
        if(getenv("NO_OPEN"))return -1;
        return directory=open(getenv("PFS_INPUT"),O_RDONLY);
    }
    // The scanner should only open the directory and individual metadata files.
    const char *ext = strrchr(p, '.');
    if (!ext || strcmp(ext, ".moggsong")) abort();
    return open(map(p),O_RDONLY);
}
long sceKernelRead(int fd,void *b,size_t n) {
    if(fd==directory){
        if(getenv("BAD_READ"))return -1;
        if(getenv("OVERSIZE"))return n+1;
        if(getenv("SHORT_READ") && n>19)n=19;
        if(getenv("REPEAT"))lseek(fd,0,SEEK_SET);
    }
    return read(fd,b,n);
}
int sceKernelClose(int fd) {
    if(fd==directory)directory=-1;
    return close(fd);
}
int sceKernelStat(const char *p, void *st) {
    struct stat s; if (stat(map(p), &s)) return -1;
    memset(st, 0, 0x80); *(unsigned short *)((char *)st + 8) = (s.st_mode & S_IFMT) == S_IFREG ? 0x8000 : 0x4000; return 0;
}

static void dump(DataNode *n, int d) {
    switch (n->type) {
    case 0: printf("%ld", n->v.i); break;
    case 1: printf("%gf", n->v.f); break;
    case 5: printf("%s", n->v.s); break;
    case 6: printf("<unhandled>"); break;
    case 0x12: printf("\"%s\"", (char *)n->v.p); break;
    case 0x10: { DataArray *a = n->v.p; printf("("); for (int i = 0; i < a->size; i++) { if (i) printf(" "); if (d > 1 && a->nodes[i].type == 0x10) printf("(...)"); else dump(&a->nodes[i], d + 1); } printf(")"); break; }
    default: printf("<t%x>", n->type);
    }
}

int main(void) {
    DataArray *cfg;
    game_DataReadString(&cfg, "(db (songs (World1 (WETWARE (mogg_path wetware.mogg) (type 0)))) (unlock_tokens (ALLTHETIME song_allthetime unlock_extra unlock_extra_desc \"ui/textures/black_square.png\" CAMPVO_song_extra)) (campaign (beat_num 0 kUnlockArena WETWARE)))");
    const char *s; game_Symbol(&s, "db"); DataArray *db = game_FindArray(cfg, s, 0);
    game_Symbol(&s, "songs"); DataArray *songs = game_FindArray(db, s, 0);
    config_root = cfg;
    amp_main(songs, db);
    if (getenv("REFRESH_STEPS")) {
        /* Each step swaps in another song tree and directory listing. */
        int steps = atoi(getenv("REFRESH_STEPS"));
        for (int i = 1; i <= steps; i++) {
            char key[32];
            snprintf(key, sizeof key, "APP0_%d", i); setenv("APP0", getenv(key), 1);
            snprintf(key, sizeof key, "PFS_INPUT_%d", i); setenv("PFS_INPUT", getenv(key), 1);
            amp_refresh();
            const char *n;
            game_Symbol(&n, "World1"); DataArray *w = game_FindArray(songs, n, 0);
            game_Symbol(&n, "unlock_tokens"); DataArray *u = game_FindArray(db, n, 0);
            game_Symbol(&n, "campaign"); DataArray *c = game_FindArray(db, n, 0);
            printf("STATE %d world", i);
            for (int k = 1; k < w->size; k++) printf(" %s", ((DataArray *)w->nodes[k].v.p)->nodes[0].v.s);
            printf(" unlock");
            for (int k = 1; k < u->size; k++) {
                DataArray *e = u->nodes[k].v.p;
                printf(" %s=%s", e->nodes[0].v.s, e->nodes[1].v.s);
            }
            printf(" campaign");
            for (int k = 1; k < c->size; k++) {
                DataArray *e = c->nodes[k].v.p;
                printf(" %s", e->nodes[e->size - 1].v.s);
            }
            printf(" refs");
            for (int k = 1; k < w->size; k++) printf(" %d", ((DataArray *)w->nodes[k].v.p)->refs);
            printf("\n");
        }
        return 0;
    }
    amp_main(songs, db);   /* second run must report "already registered" */
    fflush(stdout); if (getenv("AMP_NOREPORT")) return 0;
    game_Symbol(&s, "World1"); DataArray *w = game_FindArray(songs, s, 0);
    printf("\nWorld1 size %d, last entry:\n  ", w->size); dump(&w->nodes[w->size - 1], 1);
    DataArray *last = w->nodes[w->size - 1].v.p;
    printf("\n  file=%s  child[2].file=%s\n", last->file, ((DataArray *)last->nodes[2].v.p)->file);
    game_Symbol(&s, "bpm"); DataArray *b = game_FindArray(last, s, 0); printf("  bpm node: type %u value ", b->nodes[1].type); dump(&b->nodes[1], 0);
    game_Symbol(&s, "desc"); DataArray *de = game_FindArray(last, s, 0); printf("\n  desc node: type %u value ", de->nodes[1].type); dump(&de->nodes[1], 0);
    game_Symbol(&s, "unlock_tokens"); DataArray *u = game_FindArray(db, s, 0);
    printf("\nunlock_tokens size %d, last: ", u->size); dump(&u->nodes[u->size - 1], 1);
    game_Symbol(&s, "campaign"); DataArray *c = game_FindArray(db, s, 0);
    printf("\ncampaign size %d, last: ", c->size); dump(&c->nodes[c->size - 1], 1);
    printf("\n");
    return 0;
}

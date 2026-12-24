/* Shared Amplitude registration. Build with exactly one platform macro.
 * The adapters own filesystem, allocation and engine ABI differences. */
#include "registration.h"
#include "scan.h"
#include "io.h"
#include "text.h"

static const char T_HEAD1[] = "('";
static const char T_UNLOCK[] = " unlock_extra unlock_extra_desc 'ui/textures/black_square.png' CAMPVO_song_extra)\n(beat_num 0 0 '";
static const char T_SONG[] = ")\n('";
static const char T_TAIL[] = "\n(type 5))\n0\n";

/* moggsong text must be plain data: no {}[]#$, balanced (), depth <= 16 */
static int dta_ok(const char *p) {
    int depth = 0; char q = 0; int esc = 0;
    for (; *p; p++) {
        char c = *p;
        if (q == ';') { if (c == '\n' || c == '\r') q = 0; continue; }
        if (q) {
            if (esc) { esc = 0; continue; }
            if (c == '\\') { esc = 1; continue; }
            if (c == q) q = 0;
            continue;
        }
        if (c == '"' || c == '\'' || c == ';') { q = c; continue; }
        if (c == '{' || c == '}' || c == '[' || c == ']' || c == '#' || c == '$') return 0;
        if (c == '(') { if (++depth > 16) return 0; }
        else if (c == ')') { if (--depth < 0) return 0; }
    }
    return depth == 0 && (q == 0 || q == ';');
}

static DataArray *find_key(DataArray *entry, const char *key, int minsize) {
    const char *sym; game_Symbol(&sym, key);
    DataArray *a = game_FindArray(entry, sym, 0);
    if (!a || a->size < minsize) return 0;
    return a;
}

static int str_or_sym(DataNode *n) { return n->type == T_SYM || n->type == T_STRING; }

void release_array(DataArray *a) {
    if(a && --a->refs==0) {
        game_DataArrayDtor(a);
        game_PoolFree(sizeof(DataArray),a,"DataArray");
    }
}

/* Registered custom songs keep the metadata file under custom_songs/. */
static int is_custom(const DataArray *a) {
    const char *f = a->file, *p = AMP_SONG_REL;
    if (!f) return 0;
    while (*p) if (*f++ != *p++) return 0;
    return 1;
}

static DataArray *entry_at(DataArray *a, int i) {
    DataNode *n = &a->nodes[i];
    if (n->type != T_ARRAY || !n->v.p) return 0;
    DataArray *e = (DataArray *)n->v.p;
    return e->size >= 1 && e->nodes[0].type == T_SYM ? e : 0;
}

/* Index of the entry whose first node is the symbol, or -1. */
static int index_of(DataArray *a, const char *sym) {
    for (int i = 0; i < a->size; i++) {
        DataArray *e = entry_at(a, i);
        if (e && e->nodes[0].v.s == sym) return i;
    }
    return -1;
}

#if AMP_REFRESH
static int same_text(const char *a, const char *b) {
    while (*a && *a == *b) { a++; b++; }
    return *a == *b;
}

/* Values as the parser stores them. Strings compare by text. */
static int same_array(DataArray *a, DataArray *b);
static int same_node(DataNode *x, DataArray *xa, DataNode *y, DataArray *ya) {
    if (x->type != y->type) return 0;
    switch (x->type) {
    case T_ARRAY: case T_COMMAND: case T_PROPERTY:
        return same_array((DataArray *)x->v.p, (DataArray *)y->v.p);
    case T_STRING:
        return same_text(NODE_TEXT(x, xa), NODE_TEXT(y, ya));
    case T_INT:
        return (int)x->v.i == (int)y->v.i;
    case T_FLOAT: {
        union { float f; unsigned u; } fx, fy;
        fx.f = x->v.f; fy.f = y->v.f;
        return fx.u == fy.u;
    }
    default:
        return x->v.p == y->v.p;
    }
}
static int same_array(DataArray *a, DataArray *b) {
    if (a == b) return 1;
    if (!a || !b || a->size != b->size) return 0;
    for (int i = 0; i < a->size; i++)
        if (!same_node(&a->nodes[i], a, &b->nodes[i], b)) return 0;
    return 1;
}

/* Swap in a parsed entry. The array takes over the parser's reference. */
static void replace_node(DataArray *a, int i, DataNode *n) {
    DataNode old = a->nodes[i];
    a->nodes[i] = *n;
    n->v.i = 0; n->type = T_UNH;
    if (old.type == T_ARRAY) release_array((DataArray *)old.v.p);
}

static void mark_seen(Refresh *r, const char *sym) {
    if (!r) return;
    for (int i = 0; i < r->count; i++) if (r->ids[i] == sym) return;
    if (r->count < MAX_SEEN) r->ids[r->count++] = sym;
    else r->overflow = 1;
}
#endif

__attribute__((noinline))
void register_song(const char *name, DataArray *world1, DataArray *unlock, DataArray *campaign, Work *w) {
    char path[256], id[MAX_ID + 1];
    char *text = w->text;
    size_t nl = slen(name);
    if (nl == 0 || nl > MAX_ID) { report(name,"bad name length"); return; }
    for (size_t i = 0; i < nl; i++) {
        char c = name[i];
        if (c >= 'a' && c <= 'z') c -= 0x20;
        else if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-')) {
            report(name,"unsupported name"); return;
        }
        id[i] = c;
    }
    id[nl] = 0;

#ifdef AMP_PS3
    char *e = scat(scat(scat(scat(scat(path, w->dir), "/"), name), "/"), name);
#else
    /* <AMP_SONG_ROOT><name>/<name>.ext */
    char *e = scat(scat(scat(scat(path, AMP_SONG_ROOT), name), "/"), name);
#endif
    scat(e, ".mogg");     if (!is_file(path)) { report(name,"missing mogg"); return; }
    scat(e, ".mid");      if (!is_file(path)) { report(name,"missing mid"); return; }
    scat(e, ".moggsong");
    /* ('ID' 'ID' unlock_extra ...)\n(beat_num 0 0 'ID')\n('ID'\n<moggsong>\n(type 5))\n0\n */
    char *t = text;
    t = scat(t, T_HEAD1); t = scat(t, id); t = scat(t, "' '"); t = scat(t, id); t = scat(t, "'");
    t = scat(t, T_UNLOCK); t = scat(t, id); t = scat(t, "'");
    t = scat(t, T_SONG); t = scat(t, id); t = scat(t, "'\n");
    long n = read_file(path, t, MOGG_MAX);
    if (n < 0) { report(name,"cannot read moggsong or too large"); return; }
    char *src = t;
    if (n>=3 && (unsigned char)src[0] == 0xEF && (unsigned char)src[1] == 0xBB && (unsigned char)src[2] == 0xBF) src[0]=src[1]=src[2]=' ';
    if (!dta_ok(src)) { report(name,"unsupported syntax"); return; }

    scat(t+n, T_TAIL);

    DataArray *root = 0;
    game_DataReadString(&root, text);
    if (!root) { report(name,"parse failed"); return; }

    DataNode *rn = root->nodes;
    DataArray *u, *c, *s;
    if (root->size != 4 || rn[0].type != T_ARRAY || rn[1].type != T_ARRAY || rn[2].type != T_ARRAY) goto bad;
    u = (DataArray *)rn[0].v.p; c = (DataArray *)rn[1].v.p; s = (DataArray *)rn[2].v.p;
    if (!u || !c || !s || u->size != 6 || c->size != 4 || s->size < 6 || s->nodes[0].type != T_SYM) goto bad;

    {
        /* packed list (no pointer table, keeps the cave position independent) */
        static const char need[] = "mogg_path\0midi_path\0song_info\0tracks\0arena_path\0artist\0bpm\0title\0";
        const char *key = need;
        for (int k = 0; k < 8; k++, key += slen(key) + 1) {
            DataArray *a = find_key(s, key, 2);
            if (!a) { report(name,"missing required field"); goto done; }
            if ((k == 0 || k == 1 || k == 5 || k == 7) && !str_or_sym(&a->nodes[1])) goto bad;
        }
        /* title -> unlock entry name */
        DataArray *ti = find_key(s, "title", 2);
        const char *tsym; game_Symbol(&tsym, NODE_TEXT(&ti->nodes[1],ti));
        u->nodes[1].v.s = tsym; u->nodes[1].type = T_SYM;
        /* desc string -> symbol; keep the string alive in root[3] so root frees it */
        DataArray *de = find_key(s, "desc", 2);
        if (de && de->nodes[1].type == T_STRING) {
            const char *dsym; game_Symbol(&dsym, NODE_TEXT(&de->nodes[1],de));
            rn[3] = de->nodes[1];
            de->nodes[1].v.s = dsym; de->nodes[1].type = T_SYM;
        }
        /* bpm float -> int (truncate, like the compiled songs) */
        DataArray *bp = find_key(s, "bpm", 2);
        if (bp->nodes[1].type == T_FLOAT) {
            float bpm = bp->nodes[1].v.f;
            if (!(bpm >= 1 && bpm < 2147483648.0f)) goto bad;
            int v = (int)bpm;
            bp->nodes[1].v.i = v; bp->nodes[1].type = T_INT;
        }
        if (bp->nodes[1].type != T_INT || bp->nodes[1].v.i < 1) goto bad;
    }
    /* file name for the song arrays: custom_songs/<name>/<name>.moggsong (relative to the platform root) */
    {
        char rel[160];
        char *r = scat(scat(scat(scat(rel, AMP_SONG_REL), name), "/"), name); scat(r, ".moggsong");
        const char *fsym; game_Symbol(&fsym, rel);
        s->file = fsym;
        for (int k = 0; k < s->size; k++)
            if (s->nodes[k].type == T_ARRAY && s->nodes[k].v.p) ((DataArray *)s->nodes[k].v.p)->file = fsym;
    }
    {
        const char *sym = s->nodes[0].v.s;
        int ui = index_of(unlock, sym);
        if (ui >= 0) {
            int wi = index_of(world1, sym);
            DataArray *old = wi >= 0 ? entry_at(world1, wi) : 0;
            /* Retail songs and songs from another folder keep their entry. */
            if (!old || !is_custom(old) || old->file != s->file) {
                report(name,"already registered");
                goto done;
            }
#if AMP_REFRESH
            Refresh *r = w->refresh;
            if (r) {
                mark_seen(r, sym);
                /* A boot scan never replaces. An unchanged song stays put. */
                if (same_array(old, s) && same_array(entry_at(unlock, ui), u)) goto done;
                replace_node(world1, wi, &rn[2]);
                replace_node(unlock, ui, &rn[0]);
                r->updated++;
                report(name,"metadata changed, updated");
                goto done;
            }
#endif
            report(name,"already registered");
            goto done;
        }
    }
    if (world1->size < 1 || unlock->size < 1 || campaign->size < 1 ||
        world1->size >= 32766 || unlock->size >= 32766 || campaign->size >= 32766) goto bad;
    /* move the three entries into the game's arrays */
    if (!commit(unlock, campaign, world1, rn)) {
        report(name,"out of memory");
        goto done;
    }
#if AMP_REFRESH
    if (w->refresh) { mark_seen(w->refresh, s->nodes[0].v.s); w->refresh->added++; }
#endif
    for (int i=0; i<3; ++i) { rn[i].v.i=0; rn[i].type=T_UNH; }
    report(name,"registered in World1");
    goto done;
bad:
    report(name,"unexpected metadata");
done:
    release_array(root);
}


static int find_tables(DataArray *songs, DataArray *db, DataArray **world,
                       DataArray **unlock, DataArray **campaign) {
    if(!songs || !db){report("scan","missing songs or db");return 0;}
    *world=find_key(songs,"World1",1);
    *unlock=find_key(db,"unlock_tokens",1);
    *campaign=find_key(db,"campaign",1);
    if(!*world || !*unlock || !*campaign){
        report("scan","missing database arrays"); return 0;
    }
    return 1;
}

void amp_main(DataArray *songs,DataArray *db) {
#ifdef AMP_PS4
    printf("[Amp] PS4 shared C registration 5.2 hook\n");
#endif
    DataArray *world,*unlock,*campaign;
    if(find_tables(songs,db,&world,&unlock,&campaign))
        scan(world,unlock,campaign,0);
}

#if AMP_REFRESH
/* (beat_num 0 0 'ID') is the only campaign entry registration adds. */
static int campaign_index(DataArray *campaign, const char *id) {
    const char *beat; game_Symbol(&beat, "beat_num");
    for (int i = 0; i < campaign->size; i++) {
        DataArray *e = entry_at(campaign, i);
        if (e && e->size == 4 && e->nodes[0].v.s == beat &&
            e->nodes[3].type == T_SYM && e->nodes[3].v.s == id) return i;
    }
    return -1;
}

/* Remove a custom song whose folder is gone or no longer valid. */
static int remove_song(DataArray *world, DataArray *unlock, DataArray *campaign, int wi) {
    const char *id = entry_at(world, wi)->nodes[0].v.s;
    int ui = index_of(unlock, id), ci = campaign_index(campaign, id);
    if ((ui >= 0 && unlock->size < 2) || (ci >= 0 && campaign->size < 2)) return 0;
    if (ui >= 0 && !remove_node(unlock, ui)) return 0;
    if (ci >= 0 && !remove_node(campaign, ci)) return 0;
    if (!remove_node(world, wi)) return 0;
    report(id, "folder removed or invalid, unregistered");
    return 1;
}

void amp_refresh(void) {
    DataArray *db = find_key(game_SystemConfig(), "db", 1);
    DataArray *songs = db ? find_key(db, "songs", 1) : 0;
    DataArray *world,*unlock,*campaign;
    if (!find_tables(songs,db,&world,&unlock,&campaign)) return;
    Refresh r;
    r.count = r.overflow = r.added = r.updated = 0;
    report("refresh", "rescanning custom songs");
    if (!scan(world, unlock, campaign, &r)) {
        report("refresh", "scan incomplete, keeping current songs");
        return;
    }
    if (r.overflow) {
        report("refresh", "too many songs to track, nothing removed");
        return;
    }
    int removed = 0;
    for (int i = world->size - 1; i >= 1; i--) {
        DataArray *e = entry_at(world, i);
        if (!e || !is_custom(e)) continue;
        int seen = 0;
        for (int k = 0; k < r.count; k++) if (r.ids[k] == e->nodes[0].v.s) { seen = 1; break; }
        if (seen) continue;
        if (!remove_song(world, unlock, campaign, i)) {
            report("refresh", "out of memory, keeping remaining songs");
            break;
        }
        removed++;
    }
    report("refresh", r.added || r.updated || removed ? "song list updated" : "song list unchanged");
}
#endif

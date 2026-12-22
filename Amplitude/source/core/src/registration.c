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

static void release(DataArray *a) {
    if(a && --a->refs==0) {
        game_DataArrayDtor(a);
        game_PoolFree(sizeof(DataArray),a,"DataArray");
    }
}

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

    if (game_FindArray(unlock, s->nodes[0].v.s, 0)) { report(name,"already registered"); goto done; }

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
    if (world1->size < 1 || unlock->size < 1 || campaign->size < 1 ||
        world1->size >= 32766 || unlock->size >= 32766 || campaign->size >= 32766) goto bad;
    /* move the three entries into the game's arrays */
    if (!commit(unlock, campaign, world1, rn)) {
        report(name,"out of memory");
        goto done;
    }
    for (int i=0; i<3; ++i) { rn[i].v.i=0; rn[i].type=T_UNH; }
    report(name,"registered in World1");
    goto done;
bad:
    report(name,"unexpected metadata");
done:
    release(root);
}


void amp_main(DataArray *songs,DataArray *db) {
#ifdef AMP_PS4
    printf("[Amp] PS4 shared C registration 5.1 hook\n");
#endif
    if(!songs || !db){report("scan","missing songs or db");return;}
    DataArray *world=find_key(songs,"World1",1);
    DataArray *unlock=find_key(db,"unlock_tokens",1);
    DataArray *campaign=find_key(db,"campaign",1);
    if(!world || !unlock || !campaign){
        report("scan","missing database arrays"); return;
    }
    scan(world,unlock,campaign);
}

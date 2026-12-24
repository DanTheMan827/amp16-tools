#include "../io.h"
#include "../registration.h"

int is_file(const char *path) {
    unsigned char st[0x80];
    int rc=sceKernelStat(path, st);
    if (rc != 0) {printf("[Amp] stat %s error 0x%x\n",path,rc);return 0;}
    return ((*(u16 *)(st + 8)) & 0xF000) == 0x8000;
}

/* read whole file into buf (cap-1 max), NUL terminated; returns length or -1 */
long read_file(const char *path, char *buf, long cap) {
    int fd = sceKernelOpen(path, 0, 0);
    if (fd < 0) return -1;
    long got = 0;
    for (;;) {
        ssize_t r = sceKernelRead(fd, buf + got, (size_t)(cap - got));
        if (r < 0) { sceKernelClose(fd); return -1; }
        if (!r) break;
        got += r;
        if (got >= cap) break;
    }
    sceKernelClose(fd);
    if (got >= cap) return -2;          /* too large */
    for (long i=0;i<got;i++) if (!buf[i]) return -1;
    buf[got] = 0;
    return got;
}

void report(const char *name,const char *msg) {
    printf("[Amp] %s: %s\n",name,msg);
}
/* Allocate all three replacement arrays before changing any owner. */
int commit(DataArray *u,DataArray *c,DataArray *w,DataNode *rn){
    DataArray *a[3]={u,c,w};
    DataNode *next[3];
    for(int i=0;i<3;i++){
        size_t n=a[i]->size;
        next[i]=game_Alloc((n+1)*sizeof(DataNode),"DataNodes",0);
        if(!next[i]){
            for(int j=0;j<i;j++)
                game_Free((a[j]->size+1)*sizeof(DataNode),next[j],"DataNodes");
            return 0;
        }
        memcpy(next[i],a[i]->nodes,n*sizeof(DataNode));
        next[i][n]=rn[i];
    }
    for(int i=0;i<3;i++){
        game_Free(a[i]->size*sizeof(DataNode),a[i]->nodes,"DataNodes");
        a[i]->nodes=next[i]; a[i]->size++;
    }
    return 1;
}
/* Same allocator and sizes as commit. Release the removed array last. */
int remove_node(DataArray *a, int i) {
    size_t n = a->size;
    DataNode *next = game_Alloc((n - 1) * sizeof(DataNode), "DataNodes", 0);
    if (!next) return 0;
    DataNode gone = a->nodes[i];
    memcpy(next, a->nodes, i * sizeof(DataNode));
    memcpy(next + i, a->nodes + i + 1, (n - 1 - i) * sizeof(DataNode));
    game_Free(n * sizeof(DataNode), a->nodes, "DataNodes");
    a->nodes = next;
    a->size--;
    if (gone.type == T_ARRAY) release_array((DataArray *)gone.v.p);
    return 1;
}

#include "../io.h"
#include "../text.h"

void report(const char *name,const char *msg) {
    char line[192];
    scat(scat(scat(scat(scat(line,"[Amp] "),name),": "),msg),"\n");
    tty(line);
}
int is_file(const char *path) {
    u64 st[16];
    return !fs_stat(path,st) && ((st[0] >> 32) & 0xf000) == 0x8000;
}
long read_file(const char *path,char *buf,long cap) {
    int fd,got=0;
    if(fs_open(path,0,&fd,0,0))return -1;
    while(got<cap){
        u64 n=0;
        if(fs_read(fd,buf+got,cap-got,&n) || n>(unsigned)(cap-got)){got=-1;break;}
        if(!n)break;
        got+=(int)n;
    }
    fs_close(fd);
    if(got<1 || got==cap)return -1;
    for(int i=0;i<got;i++)if(!buf[i])return -1;
    buf[got]=0;
    return got;
}
static void append(DataArray *a,DataNode n) {
    int i=a->size;
    game_Resize(a,i+1);
    a->nodes[i]=n;
}
int commit(DataArray *u, DataArray *c, DataArray *w, DataNode *rn) {
    append(u,rn[0]); append(c,rn[1]); append(w,rn[2]); return 1;
}
/* Rotate the node to the end. Resize copies the others and releases
 * every old node, which drops the one reference the array held. */
int remove_node(DataArray *a, int i) {
    int n=a->size;
    DataNode gone=a->nodes[i];
    for(int k=i;k<n-1;k++)a->nodes[k]=a->nodes[k+1];
    a->nodes[n-1]=gone;
    game_Resize(a,n-1);
    return 1;
}

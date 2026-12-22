#include "../scan.h"
#include "../registration.h"
#include "../io.h"

void scan(DataArray *w,DataArray *u,DataArray *c){
    tty("[Amp] PS3 shared C registration 5.4\n");
    // Same platform object and region codes as the two retail backer paths.
    const unsigned char *platform = *(const unsigned char *volatile *)0xeb49ec;
    int region = platform ? *(const int *)(platform+68) : 0;
    const char *dir = region==5 ? AMP_DIR_EU : AMP_DIR_US;
    int fd;
    if(fs_opendir(dir,&fd)){
        if (region==1 || region==5 || fs_opendir((dir=AMP_DIR_EU),&fd)){
            tty("[Amp] no custom_songs directory\n");return;
        }
    }
    Work scratch; scratch.dir=dir;
    for(;;){
        Dirent d; u64 n=0;
        if(fs_readdir(fd,&d,&n)){tty("[Amp] readdir failed\n");break;}
        if(!n)break;
        if(d.type!=1 || !d.length || d.length>MAX_ID || d.name[0]=='.')continue;
        d.name[d.length]=0;
        register_song(d.name,w,u,c,&scratch);
    }
    fs_closedir(fd);
    tty("[Amp] scan done\n");
}

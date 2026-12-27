#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <time.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <sys/sysinfo.h>
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e9+t.tv_nsec;}
static int run(char*const*a){pid_t p=vfork();if(!p){int n=open("/dev/null",O_RDWR);dup2(n,1);dup2(n,2);execv(a[0],a);_exit(9);}int s;waitpid(p,&s,0);return s;}
int main(void){
  mount("dev","/dev","devtmpfs",0,"");mount("proc","/proc","proc",0,"");
  printf("LINUX READY\n");fflush(stdout);
  double t=now();for(int i=0;i<200000;i++)syscall(SYS_getpid);printf("BENCH system call | %.0f ns\n",(now()-t)/200000);
  int a[2],b[2];pipe(a);pipe(b);char c=1;pid_t p=fork();if(!p){for(;;){if(read(a[0],&c,1)<1)_exit(0);write(b[1],&c,1);}}
  t=now();for(int i=0;i<5000;i++){write(a[1],&c,1);read(b[0],&c,1);}printf("BENCH round trip between two programs | %.0f ns\n",(now()-t)/5000);kill(p,9);
  char*tr[]={"/bin/busybox","true",0};run(tr);t=now();for(int i=0;i<30;i++)run(tr);printf("BENCH start a program | %.0f ns\n",(now()-t)/30);
  char*tc[]={"/bin/tcc","-c","/tmp/bricks.c","-o","/tmp/o.o",0};int s=run(tc);t=now();for(int i=0;i<20;i++)run(tc);printf("BENCH tcc compiles bricks.c (%d) | %.0f ns\n",s,(now()-t)/20);
  char*mk[]={"/bin/busybox","mke2fs","/dev/sda",0};run(mk);
  int m=mount("/dev/sda","/mnt","ext4",0,"");printf("mount %d\n",m);
  char*q=aligned_alloc(4096,16384);memset(q,7,16384);
  t=now();for(int i=0;i<8;i++){int f=open("/mnt/f",O_CREAT|O_WRONLY,0644);write(f,q,16384);fsync(f);close(f);}printf("BENCH 16 KiB file written and confirmed | %.0f ns\n",(now()-t)/8);
  t=now();for(int i=0;i<8;i++){int f=open("/mnt/f",O_RDONLY|O_DIRECT);if(read(f,q,16384)!=16384)printf("?");close(f);}printf("BENCH 16 KiB file read from disk | %.0f ns\n",(now()-t)/8);
  t=now();for(int i=0;i<200;i++){int f=open("/mnt/f",O_RDONLY);read(f,q,16384);close(f);}printf("BENCH 16 KiB file read from cache | %.0f ns\n",(now()-t)/200);
  FILE*f=fopen("/proc/meminfo","r");char l[200];long tot=0,av=0;while(fgets(l,200,f)){sscanf(l,"MemTotal: %ld",&tot);sscanf(l,"MemFree: %ld",&av);}printf("BENCH memory: total %ld KiB, free %ld KiB\n",tot,av);
  printf("DONE\n");fflush(stdout);sleep(1);reboot(RB_POWER_OFF);
}

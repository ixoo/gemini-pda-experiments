// SPDX-License-Identifier: GPL-2.0-only
/* GPU jobs of some ms with idle gaps, each timed, with the SODI entries made during it.
 * usage: hang SECONDS SIZE GAP_MS */
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define L(r,n,...) r (*n)(__VA_ARGS__)
#define G(h,n) do { n = (void *)dlsym(h, #n); if (!n) { puts("no " #n); return 3; } } while (0)
static double now(void){struct timespec t;clock_gettime(CLOCK_BOOTTIME,&t);return t.tv_sec+t.tv_nsec/1e9;}
static long sodi(void){FILE*f=fopen("/sys/devices/system/cpu/cpu0/cpuidle/state1/usage","r");long v=-1;if(f){if(fscanf(f,"%ld",&v)!=1)v=-1;fclose(f);}return v;}
static void nap(int ms){struct timespec t={ms/1000,ms%1000*1000000L};nanosleep(&t,NULL);}
int main(int c,char**v){
 L(void*,eglGetProcAddress,const char*);L(int,eglInitialize,void*,int*,int*);L(int,eglChooseConfig,void*,const int*,void**,int,int*);
 L(int,eglBindAPI,unsigned);L(void*,eglCreatePbufferSurface,void*,void*,const int*);L(void*,eglCreateContext,void*,void*,void*,const int*);
 L(int,eglMakeCurrent,void*,void*,void*,void*);
 L(unsigned,glCreateShader,unsigned);L(void,glShaderSource,unsigned,int,const char**,const int*);L(void,glCompileShader,unsigned);
 L(unsigned,glCreateProgram,void);L(void,glAttachShader,unsigned,unsigned);L(void,glBindAttribLocation,unsigned,unsigned,const char*);
 L(void,glLinkProgram,unsigned);L(void,glUseProgram,unsigned);L(int,glGetUniformLocation,unsigned,const char*);
 L(void,glVertexAttribPointer,unsigned,int,unsigned,unsigned char,int,const void*);L(void,glEnableVertexAttribArray,unsigned);
 L(void,glViewport,int,int,int,int);L(void,glUniform1f,int,float);L(void,glDrawArrays,unsigned,int,int);L(void,glFinish,void);
 L(void,glReadPixels,int,int,int,int,unsigned,unsigned,void*);L(unsigned,glGetError,void);L(const unsigned char*,glGetString,unsigned);
 if(c<4)return 3;
 int secs=atoi(v[1]),size=atoi(v[2]),gap=atoi(v[3]);
 void*e=dlopen("libEGL.so.1",RTLD_NOW),*g=dlopen("libGLESv2.so.2",RTLD_NOW);if(!e||!g){puts(dlerror());return 3;}
 G(e,eglGetProcAddress);G(e,eglInitialize);G(e,eglChooseConfig);G(e,eglBindAPI);G(e,eglCreatePbufferSurface);G(e,eglCreateContext);G(e,eglMakeCurrent);
 G(g,glCreateShader);G(g,glShaderSource);G(g,glCompileShader);G(g,glCreateProgram);G(g,glAttachShader);G(g,glBindAttribLocation);G(g,glLinkProgram);
 G(g,glUseProgram);G(g,glGetUniformLocation);G(g,glVertexAttribPointer);G(g,glEnableVertexAttribArray);G(g,glViewport);G(g,glUniform1f);
 G(g,glDrawArrays);G(g,glFinish);G(g,glReadPixels);G(g,glGetError);G(g,glGetString);
 void*(*gpd)(unsigned,void*,const int*)=(void*)eglGetProcAddress("eglGetPlatformDisplayEXT");
 void*d=gpd(0x31DD,0,0),*cfg;int n=0;
 const int ca[]={0x3033,1,0x3040,4,0x3024,8,0x3023,8,0x3022,8,0x3021,8,0x3038},sa[]={0x3057,size,0x3056,size,0x3038},xa[]={0x3098,2,0x3038};
 if(!d||!eglInitialize(d,0,0)||!eglChooseConfig(d,ca,&cfg,1,&n)||!n||!eglBindAPI(0x30A0)){puts("egl");return 3;}
 void*s=eglCreatePbufferSurface(d,cfg,sa),*x=eglCreateContext(d,cfg,0,xa);
 if(!s||!x||!eglMakeCurrent(d,s,s,x)){puts("ctx");return 3;}
 if(!strstr((const char*)glGetString(0x1F01),"T880")){printf("renderer %s\n",glGetString(0x1F01));return 3;}
 const char*vs="attribute vec2 p;void main(){gl_Position=vec4(p,0.0,1.0);}";
 const char*fs="precision highp float;uniform float u;void main(){float x=u+gl_FragCoord.x*0.001;for(int i=0;i<32;i++)x=fract(sin(x*12.9898+0.5)*43.5453);gl_FragColor=vec4(0.5,x,0.0,1.0);}";
 unsigned a=glCreateShader(0x8B31),b=glCreateShader(0x8B30),p=glCreateProgram();
 glShaderSource(a,1,&vs,0);glCompileShader(a);glShaderSource(b,1,&fs,0);glCompileShader(b);
 glAttachShader(p,a);glAttachShader(p,b);glBindAttribLocation(p,0,"p");glLinkProgram(p);glUseProgram(p);
 static const float tri[]={-1,-1,3,-1,-1,3};glVertexAttribPointer(0,2,0x1406,0,0,tri);glEnableVertexAttribArray(0);glViewport(0,0,size,size);
 glUniform1f(glGetUniformLocation(p,"u"),0.25f);
 unsigned char f0[4],px[4];double t0=now(),sum=0,mx=0;long jobs=0,slow=0,bad=0,in=0,with=0,s0=sodi();srand(1);
 while(now()-t0<secs){
  long u=sodi();double q=now();glDrawArrays(4,0,3);glFinish();double dt=now()-q;long k=sodi()-u;
  glReadPixels(size/2,size/2,1,1,0x1908,0x1401,px);
  if(!jobs)memcpy(f0,px,4);else if(memcmp(f0,px,4))bad++;
  if(glGetError())bad++;
  jobs++;sum+=dt;if(dt>mx)mx=dt;in+=k;if(k)with++;
  if(dt>0.3){slow++;printf("slow job %ld: %.0f ms, %ld SODI entries in it, at %.1f s\n",jobs,dt*1e3,k,now()-t0);fflush(stdout);}
  if(gap)nap(rand()%gap+1);
 }
 printf("jobs %ld mean %.1f ms max %.0f ms slow %ld wrong %ld | SODI entries: in jobs %ld (%ld jobs), total %ld\n",jobs,sum/jobs*1e3,mx*1e3,slow,bad,in,with,sodi()-s0);
 return slow||bad;
}

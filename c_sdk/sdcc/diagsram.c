#include "process.h"
/* Direct mapper probe, save/restore two bytes per bank. No kernel calls while mapped.
   Raw mapper use must not be preempted (M2d): interrupts stay off until SRAM
   bank 0 is selected again, so no other task can run with this mapping. */
#define SEL (*(volatile unsigned char *)0x4000u)
#define LO (*(volatile unsigned char *)0xbdffu)
#define HI (*(volatile unsigned char *)0xbfffu)
static unsigned char lo[16],hi[16];
int main(void){
 unsigned char i,err=0,n=1+(storage_capacity()>>4);
 __asm__("di");
 for(i=0;i<n;i++){SEL=i;lo[i]=LO;hi[i]=HI;}
 for(i=0;i<n;i++){SEL=i;LO=0x50+i;HI=0xa0+i;}
 for(i=0;i<n;i++){SEL=i;if(!err&&LO!=0x50+i){unsigned char v=LO;err=(!i&&v>0x50&&v<0x60)?0x40+(v-0x50):0x10+i;}if(!err&&HI!=0xa0+i)err=0x20+i;}
 for(i=0;i<n;i++){SEL=i;LO=lo[i];HI=hi[i];}
 for(i=0;i<n;i++){SEL=i;if(!err&&(LO!=lo[i]||HI!=hi[i]))err=0x30+i;}
 SEL=0;__asm__("ei");return err;
}

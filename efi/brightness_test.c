/* Temporary, nonpersistent UEFI brightness test. No SPI writes. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64;
typedef u64 UINTN, STATUS; typedef void *HANDLE;
#define EFI __attribute__((ms_abi))
#define ERROR(x) ((x)>>63)
typedef struct {u32 a;u16 b,c;u8 d[8];} GUID;
typedef struct {GUID guid;void *table;} CT;
typedef struct {u8 hdr[24];void *vendor;u32 rev,pad;void *inhandle,*in,*outhandle;void **out;void *errhandle,*err,*rt;void **bs;UINTN count;CT *ct;} ST;
static ST *st; static void **bs;
static const GUID acpi2={0x8868e871,0xe4f1,0x11d3,{0xbc,0x22,0,0x80,0xc7,0x3c,0x88,0x81}};
static const GUID acpi1={0xeb9d2d30,0x2d88,0x11d3,{0x9a,0x16,0,0x90,0x27,0x3f,0xc1,0x4d}};
static const GUID fs={0x964e5b22,0x6459,0x11d2,{0x8e,0x39,0,0xa0,0xc9,0x69,0x72,0x3b}};
static const GUID dp={0x09576e91,0x6d3f,0x11d2,{0x8e,0x39,0,0xa0,0xc9,0x69,0x72,0x3b}};
static const GUID li={0x5b1b31a1,0x9562,0x11d2,{0x8e,0x3f,0,0xa0,0xc9,0x69,0x72,0x3b}};
static const u16 path[]=L"\\EFI\\Microsoft\\Boot\\bootmgfw.efi";
static const u8 oldset[]={0x14,0x1e,0x5f,0x42,0x43,0x4d,1,0xa0,0x17,0x90,0x92,0x95,0x68,0,0x92,0x94,0x68,0x0a,0x64,0x41,0x49,0x4e,0x54,1,0x68,0x70,0x68,0x42,0x52,0x54,0x4c};
static const u8 oldget[]={0x14,0x0b,0x5f,0x42,0x51,0x43,0,0xa4,0x42,0x52,0x54,0x4c};
/* A genuine DIR64 relocation is inserted at this anchor by the PE build. */
static void *volatile relocation_anchor __attribute__((used))=(void*)&relocation_anchor;
#include "brightness_fragment.h"
static void copy(void *dst,const void *src,UINTN n){u8 *d=dst;const u8 *s=src;while(n--)*d++=*s++;}
static int eq(const void *a,const void *b,UINTN n){const u8 *x=a,*y=b;while(n--)if(*x++!=*y++)return 0;return 1;}
static u32 rd32(const void *p){const u8 *b=p;return (u32)b[0]|(u32)b[1]<<8|(u32)b[2]<<16|(u32)b[3]<<24;}
static u64 rd64(const void *p){return rd32(p)|((u64)rd32((const u8*)p+4)<<32);}
static void wr32(void *p,u32 v){u8 *b=p;for(int i=0;i<4;i++)b[i]=v>>(8*i);}
static void wr64(void *p,u64 v){wr32(p,v);wr32((u8*)p+4,v>>32);}
static u8 sum(const u8 *p,UINTN n){u8 s=0;while(n--)s+=*p++;return s;}
static void checksum(u8 *p,u32 n){p[9]=0;p[9]=-sum(p,n);}
static void **logfile;
static void initlog(HANDLE image){void *loaded=0;void **volume=0,**root=0;HANDLE device;
 if(ERROR(((STATUS(EFI *)(HANDLE,const GUID*,void**))bs[16])(image,&li,&loaded))||!loaded)return;
 device=*(HANDLE*)((u8*)loaded+24);
 if(ERROR(((STATUS(EFI *)(HANDLE,const GUID*,void**))bs[16])(device,&fs,(void**)&volume))||!volume)return;
 if(ERROR(((STATUS(EFI *)(void*,void***))volume[1])(volume,&root))||!root)return;
 /* EFI_FILE_PROTOCOL has a 64-bit revision followed by function slots. */
 if(ERROR(((STATUS(EFI *)(void*,void***,const u16*,u64,u64))root[1])(root,&logfile,L"\\GMUXLOG.TXT",0x8000000000000003ULL,0)))logfile=0;
 ((STATUS(EFI *)(void*))root[2])(root);
 if(logfile)((STATUS(EFI *)(void*,u64))logfile[7])(logfile,0xffffffffffffffffULL);
}
static void msg(const u16 *s){if(logfile){char ascii[256];UINTN n=0;while(s[n]&&n<sizeof(ascii)){ascii[n]=(char)s[n];n++;}((STATUS(EFI *)(void*,UINTN*,void*))logfile[5])(logfile,&n,ascii);((STATUS(EFI *)(void*))logfile[10])(logfile);}if(st->out&&st->out[1])((STATUS(EFI *)(void*,const u16*))st->out[1])(st->out,s);}
static void hexmsg(u32 x){u16 s[12]=L"00000000\r\n";for(int i=7;i>=0;i--){s[i]=L"0123456789ABCDEF"[x&15];x>>=4;}msg(s);}
static void stall(void){((STATUS(EFI *)(UINTN))bs[28])(5000000);}
static STATUS pool(UINTN sz,void **p){return ((STATUS(EFI *)(int,UINTN,void**))bs[5])(4,sz,p);}
static void freepool(void *p){((STATUS(EFI *)(void*))bs[6])(p);}
static u8 *find(u8 *p,u32 len,const u8 *needle,u32 n){u8 *r=0;for(u32 i=36;i+n<=len;i++)if(eq(p+i,needle,n)){if(r)return 0;r=p+i;}return r;}
static u8 *fadts[8];static u32 original32[8];static u64 original64[8];static u32 nf;static u8 *dsdt;
static int addroot(u8 *r,int wide){if(!r)return 1;u32 len=rd32(r+4),step=wide?8:4;if(!eq(r,wide?"XSDT":"RSDT",4)||len<36||len>65536||(len-36)%step||sum(r,len))return 0;
 for(u32 i=36;i<len;i+=step){u8 *f=(u8*)(wide?rd64(r+i):rd32(r+i));if(!f||!eq(f,"FACP",4))continue;u32 l=rd32(f+4);if(l<44||l>4096||sum(f,l))return 0;u8 *d=(u8*)(u64)rd32(f+40);if(l>=148&&rd64(f+140)){u8 *xd=(u8*)rd64(f+140);if(d&&d!=xd)return 0;d=xd;}if(!d||(dsdt&&dsdt!=d))return 0;dsdt=d;int seen=0;for(u32 j=0;j<nf;j++)if(fadts[j]==f)seen=1;if(!seen){if(nf==8)return 0;fadts[nf++]=f;}}
 return 1;}
static int getacpi(void){for(UINTN i=0;i<st->count;i++){CT *c=st->ct+i;int v2=eq(&c->guid,&acpi2,16);if(!v2&&!eq(&c->guid,&acpi1,16))continue;u8 *r=c->table;if(!r||!eq(r,"RSD PTR ",8)||sum(r,20))return 0;if(!addroot((u8*)(u64)rd32(r+16),0))return 0;if(v2&&r[15]>=2){u32 l=rd32(r+20);if(l<36||l>4096||sum(r,l)||!addroot((u8*)rd64(r+24),1))return 0;}}
 return nf&&dsdt&&eq(dsdt,"DSDT",4);}
static u8 *getvbt(void){u32 addr=0x800010fc,val;__asm__ volatile("outl %0,%1"::"a"(addr),"Nd"((u16)0xcf8));__asm__ volatile("inl %1,%0":"=a"(val):"Nd"((u16)0xcfc));msg(L"ASLS: ");hexmsg(val);if(!val||val==0xffffffff||val>0xffffdfff)return 0;u8 *o=(u8*)(u64)val; /* Apple may supply an unaligned but valid exact pointer. */
 if(!eq(o,"IntelGraphicsMem",16)){msg(L"OpRegion signature mismatch: ");hexmsg(rd32(o));hexmsg(rd32(o+4));return 0;}
 u8 *v=o+0x400;msg(L"OpRegion signature OK; VBT header/flags: ");hexmsg(rd32(v+24));hexmsg(rd32(v+0x5aa));if(!eq(v,"$VBT SANDYBRIDGE-M",18)||v[24]!=0x91||v[25]!=0x0f||v[0x596]!=12||v[0x597]!=19||(v[0x5aa]!=0xff&&v[0x5aa]!=0xf7)||v[0x5ab]!=0x81)return 0;
 if(!eq(v+0xf15,"\x2b\x61\x00\x06",4))return 0;
 for(int i=0;i<16;i++)if(!eq(v+0xf19+i*6,"\x4a\xc8\x00\x00\x58\xaa",6))return 0;return v;}
static HANDLE loadwin(HANDLE image){HANDLE *hs=0,result=0;UINTN n=0;STATUS s=((STATUS(EFI *)(int,const GUID*,void*,UINTN*,HANDLE**))bs[36])(2,&fs,0,&n,&hs);if(ERROR(s))return 0;
 for(UINTN i=0;i<n&&!result;i++){u8 *p=0;s=((STATUS(EFI *)(HANDLE,const GUID*,void**))bs[16])(hs[i],&dp,(void**)&p);if(ERROR(s)||!p)continue;UINTN off=0;while(off<4096){u16 l=p[off+2]|p[off+3]<<8;if(l<4||off+l>4096)break;if(p[off]==0x7f)break;off+=l;}if(off>=4096||p[off]!=0x7f||p[off+1]!=0xff)continue;u8 *q=0;UINTN node=4+sizeof(path);if(ERROR(pool(off+node+4,(void**)&q)))continue;copy(q,p,off);q[off]=4;q[off+1]=4;q[off+2]=node;q[off+3]=node>>8;copy(q+off+4,path,sizeof(path));q[off+node]=0x7f;q[off+node+1]=0xff;q[off+node+2]=4;q[off+node+3]=0;HANDLE h=0;s=((STATUS(EFI *)(u8,HANDLE,void*,void*,UINTN,HANDLE*))bs[22])(0,image,q,0,0,&h);freepool(q);if(!ERROR(s))result=h;}
 freepool(hs);return result;}
STATUS EFI efi_main(HANDLE image,ST *system){st=system;bs=st->bs+3;initlog(image);msg(L"\r\ngMux brightness test v5: RAM only, PWM type NONE\r\n");if(relocation_anchor!=(void*)&relocation_anchor){msg(L"STOP: image relocation failed.\r\n");stall();return 1;}
 if(!getacpi()){msg(L"STOP: ACPI tables not recognised. Nothing changed.\r\n");stall();return 1;}
 u32 len=rd32(dsdt+4);msg(L"DSDT size: ");hexmsg(len);if(len<0x2300||len>65536||sum(dsdt,len)){msg(L"STOP: DSDT checksum/length unexpected.\r\n");stall();return 1;}
 int already=(len>sizeof(fragment)&&eq(dsdt+len-sizeof(fragment),fragment,sizeof(fragment)));
 u8 *a=find(dsdt,len,oldset,sizeof(oldset)),*b=a?a+sizeof(oldset):0; /* AMD has an identical _BQC; select only the one immediately after Intel _BCM. */
 if(!already&&(!a||b+sizeof(oldget)>dsdt+len||!eq(b,oldget,sizeof(oldget)))){msg(L"STOP: Intel brightness methods not matched.\r\n");stall();return 1;}
 msg(L"Intel AML matched.\r\n");u8 *v=getvbt();if(!v){msg(L"STOP: Intel OpRegion VBT not matched.\r\n");stall();return 1;}
 HANDLE win=loadwin(image);if(!win){msg(L"STOP: Windows boot manager not found.\r\n");stall();return 1;}
 msg(L"Windows boot manager found.\r\n");u64 mem=0xffffffff;u32 total=len+sizeof(fragment);if(!already){if(ERROR(((STATUS(EFI *)(int,int,UINTN,u64*))bs[2])(1,9,(total+4095)/4096,&mem))){msg(L"STOP: ACPI allocation failed.\r\n");stall();return 1;}
 u8 *d=(u8*)mem;copy(d,dsdt,len);u8 *m=d+(a-dsdt)+7;copy(m,"GBST\x68",5);for(int i=5;i<24;i++)m[i]=0xa3;copy(d+(b-dsdt)+7,"\xa4""GBGT",5);copy(d+len,fragment,sizeof(fragment));wr32(d+4,total);checksum(d,total);
 for(u32 i=0;i<nf;i++){u8 *f=fadts[i];u32 l=rd32(f+4);original32[i]=rd32(f+40);wr32(f+40,mem);if(l>=148){original64[i]=rd64(f+140);wr64(f+140,mem);}checksum(f,l);}
 }else msg(L"Existing patched ACPI retained.\r\n");
 u8 oldflag=v[0x5aa],oldsum=v[26];v[0x5aa]=0xf7;v[26]+=oldflag-0xf7;
 for(int i=0;i<16;i++){v[0xf19+i*6]=0x48;v[26]+=2;}
 msg(L"ACPI and VBT patched in RAM. Starting Windows...\r\n");stall();if(logfile){((STATUS(EFI *)(void*))logfile[2])(logfile);logfile=0;}
 STATUS s=((STATUS(EFI *)(HANDLE,UINTN*,u16**))bs[23])(win,0,0);
 /* If StartImage returns, undo RAM modifications. */
 v[0x5aa]=oldflag;v[26]=oldsum;for(int i=0;i<16;i++)v[0xf19+i*6]=0x4a;if(!already){for(u32 i=0;i<nf;i++){u8 *f=fadts[i];u32 l=rd32(f+4);wr32(f+40,original32[i]);if(l>=148)wr64(f+140,original64[i]);checksum(f,l);}((STATUS(EFI *)(u64,UINTN))bs[3])(mem,(total+4095)/4096);}initlog(image);msg(L"Windows returned. RAM changes rolled back.\r\n");stall();return s;}

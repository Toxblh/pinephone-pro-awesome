#!/usr/bin/python3
"""bench.py SCENARIO [ROUNDS] : real touches through /dev/uinput, frames counted at the display plane.
scenarios: list (scroll the app grid), panel (open and close the top panel), fold (home bar up and down), shot
Panel pixels 720x1440. Runs in the VM and on a phone (needs /dev/uinput and /dev/dri/card0)."""
import os,fcntl,struct,time,sys,ctypes,threading
fd=os.open('/dev/uinput',os.O_WRONLY|os.O_NONBLOCK)
W=lambda nr:(1<<30)|(4<<16)|(0x55<<8)|nr
for e in(0,1,3):fcntl.ioctl(fd,W(100),e)
fcntl.ioctl(fd,W(101),0x14a);fcntl.ioctl(fd,W(110),1)
for a,m in((0,719),(1,1439),(0x2f,4),(0x35,719),(0x36,1439),(0x39,65535)):
    fcntl.ioctl(fd,W(103),a)
    fcntl.ioctl(fd,(1<<30)|(28<<16)|(0x55<<8)|4,struct.pack('Hxxiiiiii',a,0,0,m,0,0,10 if a in(0,1,0x35,0x36) else 0))
fcntl.ioctl(fd,(1<<30)|(92<<16)|(0x55<<8)|3,struct.pack('HHHH80sI',3,0x1209,1,1,b'frame-test touch',0))
fcntl.ioctl(fd,(0x55<<8)|1);time.sleep(2)
ev=lambda t,c,v:os.write(fd,struct.pack('qqHHi',0,0,t,c,v))
def pos(x,y):
    for c,v in((0x35,x),(0x36,y),(0,x),(1,y)):ev(3,c,v)
tid=0
def swipe(x0,y0,x1,y1,ms):
    global tid;tid+=1
    ev(3,0x2f,0);ev(3,0x39,tid);pos(x0,y0);ev(1,0x14a,1);ev(0,0,0);a=time.monotonic();k=max(1,ms//8)
    for j in range(1,k+1):
        w=a+j*.008-time.monotonic()
        if w>0: time.sleep(w)
        pos(x0+(x1-x0)*j//k,y0+(y1-y0)*j//k);ev(0,0,0)
    ev(3,0x39,-1);ev(1,0x14a,0);ev(0,0,0)
card=os.open('/dev/dri/card0',os.O_RDWR|os.O_CLOEXEC)
def call(nr,b): fcntl.ioctl(card,(3<<30)|(len(b)<<16)|(0x64<<8)|nr,b,True);return b
fcntl.ioctl(card,(1<<30)|(16<<16)|(0x64<<8)|0x0d,struct.pack('QQ',2,1))
b=bytearray(16);call(0xB5,b);k=struct.unpack_from('I',b,8)[0];pl=(ctypes.c_uint32*k)();struct.pack_into('QI',b,0,ctypes.addressof(pl),k);call(0xB5,b)
def st():
    o=[]
    for p in pl:
        q=bytearray(32);struct.pack_into('I',q,0,p);call(0xB6,q);o.append(struct.unpack_from('I',q,8)[0])
    return o
ts=[];stop=False
def watch():
    last=st()
    while not stop:
        s=st()
        if s!=last: ts.append(time.monotonic());last=s
        time.sleep(.001)
S={'list':[(360,1100,360,500,200),(360,500,360,1100,200)],'panel':[(360,3,360,1100,300),(360,1435,360,300,300)],'fold':[(360,1435,360,300,300),(360,300,360,1435,300)]}
def cpu(n):
    for p in os.listdir('/proc'):
        if p.isdigit():
            try:
                if open(f'/proc/{p}/comm').read().strip()==n:
                    f=open(f'/proc/{p}/stat').read().rsplit(')',1)[1].split();return (int(f[11])+int(f[12]))*10
            except OSError: pass
    return 0
name=sys.argv[1];rounds=int(sys.argv[2]) if len(sys.argv)>2 else 4
c0={n:cpu(n) for n in('phosh','phoc')};threading.Thread(target=watch,daemon=True).start();t0=time.monotonic()
for r in range(rounds):
    for s in S[name]: swipe(*s);time.sleep(1.5)
stop=True;d=[(y-x)*60 for x,y in zip(ts,ts[1:])];m=[max(1,round(x)) for x in d if x<20]
c1={n:cpu(n)-c0[n] for n in c0};f=len(ts)
print(f'{name}: {60*len(m)/max(1,sum(m)):.1f} fps while moving, frames {f}, late {sum(x>1 for x in m)}, worst {max(m,default=0)};  CPU per frame: phosh {c1["phosh"]/max(1,f):.2f} ms, phoc {c1["phoc"]/max(1,f):.2f} ms')
fcntl.ioctl(fd,(0x55<<8)|2)

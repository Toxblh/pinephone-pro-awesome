#!/usr/bin/python3
"""rotate.py [ROUNDS] : as root on a phone. Turns the screen with wlr-randr and reports the frames until the picture is still:
first frame, longest gap, last frame, CPU of phosh and phoc. Ends upright."""
import sys,subprocess,os,time,pwd
N=int(sys.argv[1]) if len(sys.argv)>1 else 2;src=open(os.path.dirname(os.path.abspath(__file__))+'/bench.py').read()
sys.argv=['x','list','0'];exec(src.split('S={')[0]);exec('def cpu'+src.split('def cpu')[1].split('name=sys.argv')[0])
u=os.environ.get('BENCH_USER') or next(open(f'/proc/{p}/status').read().split('Uid:')[1].split()[0] for p in os.listdir('/proc') if p.isdigit() and open(f'/proc/{p}/comm').read().strip()=='phosh')
name=pwd.getpwuid(int(u)).pw_name;out=os.environ.get('OUTPUT','DSI-1')
def turn(t): subprocess.run(['runuser','-u',name,'--','env',f'XDG_RUNTIME_DIR=/run/user/{u}','WAYLAND_DISPLAY=wayland-0','wlr-randr','--output',out,'--transform',t],check=True)
threading.Thread(target=watch,daemon=True).start()
for i in range(N):
    for t in('90','normal'):
        time.sleep(2);k=len(ts);c={n:cpu(n) for n in('phosh','phoc')};a=time.monotonic();turn(t);b=time.monotonic();time.sleep(3)
        f=[x-a for x in ts[k:] if 0<x-a<3];g=max((y-x for x,y in zip(f,f[1:])),default=0)
        print(f'{t:>6}: command {1e3*(b-a):.0f} ms, first frame {1e3*f[0]:.0f}, last {1e3*f[-1]:.0f}, longest gap {1e3*g:.0f}, frames {len(f)}; CPU phosh {cpu("phosh")-c["phosh"]} ms, phoc {cpu("phoc")-c["phoc"]} ms' if f else f'{t}: no frames')
stop=True;fcntl.ioctl(fd,(0x55<<8)|2)

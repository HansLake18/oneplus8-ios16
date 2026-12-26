#!/usr/bin/env python3
# USB 串口抓包：python3 serial-stamp.py <seconds> <logfile>
# 同一设备同一时间只能运行一个实例（双读会拆分日志导致时间轴错乱）。
import os,select,termios,time,glob,sys
if len(sys.argv)<3:
    sys.exit('usage: serial-stamp.py <seconds> <logfile>')
secs=float(sys.argv[1]); out=sys.argv[2]
t0=time.time(); seen=None; pend=b''
f=open(out,'ab')
while time.time()-t0<secs:
    ports=glob.glob('/dev/cu.usbmodem*')
    if not ports:
        seen=None; time.sleep(0.2); continue
    p=ports[0]
    if p!=seen:
        try:
            fd=os.open(p,os.O_RDONLY|os.O_NONBLOCK)
            a=termios.tcgetattr(fd); a[4]=a[5]=termios.B115200
            a[2]|=termios.CLOCAL|termios.CREAD; a[0]=a[1]=a[3]=0
            termios.tcsetattr(fd,termios.TCSANOW,a); seen=p
        except OSError:
            time.sleep(0.2); continue
    r,_,_=select.select([fd],[],[],0.2)
    if not r: continue
    try: c=os.read(fd,65536)
    except OSError: c=b''
    if not c:
        try: os.close(fd)
        except OSError: pass
        seen=None; continue
    pend+=c
    while b'\n' in pend:
        line,pend=pend.split(b'\n',1)
        f.write(b'[%7.2f] '%(time.time()-t0)+line+b'\n')
    f.flush()
f.write(b'=== end ===\n'); f.close()

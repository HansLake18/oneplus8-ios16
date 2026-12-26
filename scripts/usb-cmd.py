#!/usr/bin/env python3
"""Send a line to the kebab USB serial command interface and collect output.

Usage: python3 scripts/usb-cmd.py '<command>' [seconds] [logfile]
The command is written with a trailing newline (raw, no editing). Output is
printed and appended to logfile (default logs/usb-last.log)."""
import os, sys, time, select, glob, termios

cmd = sys.argv[1]
secs = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
logp = sys.argv[3] if len(sys.argv) > 3 else 'logs/usb-last.log'

p = glob.glob('/dev/cu.usbmodem*')[0]
fd = os.open(p, os.O_RDWR | os.O_NONBLOCK)
a = termios.tcgetattr(fd)
a[4] = a[5] = termios.B115200
a[2] |= termios.CLOCAL | termios.CREAD
a[0] = a[1] = a[3] = 0
termios.tcsetattr(fd, termios.TCSANOW, a)

# brief drain so old output does not mix in
end = time.time() + 0.3
while time.time() < end:
    r, _, _ = select.select([fd], [], [], 0.05)
    if r:
        try: os.read(fd, 65536)
        except OSError: break

if not cmd.endswith('\n'):
    cmd += '\n'
os.write(fd, cmd.encode())

out = b''
end = time.time() + secs
while time.time() < end:
    r, _, _ = select.select([fd], [], [], 0.2)
    if r:
        try: c = os.read(fd, 65536)
        except OSError: c = b''
        if c:
            out += c
os.close(fd)
os.makedirs(os.path.dirname(logp) or '.', exist_ok=True)
with open(logp, 'ab') as f:
    f.write(b'=== cmd: ' + cmd.encode() + b' ===\n')
    f.write(out)
txt = out.decode('utf-8', 'replace')
sys.stdout.write(txt)

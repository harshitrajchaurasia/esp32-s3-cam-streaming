"""usage: run_test.py IP   Radio tests run one at a time: they share one radio."""
import socket, sys, time, threading
ip, SEC = sys.argv[1], 3
def cmd(l):
    s = socket.create_connection((ip, 5001), timeout=15); s.sendall(l.encode() + b"\n")
    r = s.recv(100).decode().strip(); s.close(); return r
def tcp(win, conns=1):
    got = [0] * conns
    def one(i):
        s = socket.create_connection((ip, 5001), timeout=10); s.sendall(f"T {SEC*1000} {win}\n".encode())
        try:
            while d := s.recv(65536): got[i] += len(d)
        except OSError: pass
        s.close()
    t = time.time(); th = [threading.Thread(target=one, args=(i,)) for i in range(conns)]
    [x.start() for x in th]; [x.join() for x in th]
    return sum(got) / 1024 / (time.time() - t)
def udp():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
    s.settimeout(1); s.sendto(str(SEC * 1000).encode(), (ip, 5000)); n = 0; t = time.time()
    try:
        while True: n += len(s.recv(2000)); end = time.time()
    except socket.timeout: pass
    return n / 1024 / (end - t) if n else 0
print("KB/s          stock-TCP  4xTCP  win+6K  win+12K  win+17K    UDP", flush=True)
for mhz in (0, 8, 20, 8, 0):
    r = cmd(f"C {mhz}"); time.sleep(.5)
    v = [tcp(0), tcp(0, 4), tcp(5744), tcp(11488), tcp(17232), udp()]
    print(f"clock {mhz:2} ({r}) " + "  ".join(f"{x:6.0f}" for x in v), flush=True)

"""Measure the live stream: pictures/s, KB/s and ping. Run while wifi_live_stream is on the board.
python measure_stream.py COM10 <board-ip> "size=svga&q=12" "size=hd&q=10"
Takes over the single viewer slot, so refresh your browser afterwards.
"""
import serial, subprocess, sys, time, urllib.request, re, threading
port, ip = sys.argv[1], sys.argv[2]
ser = serial.Serial(port, 115200, timeout=0.2)
for query in sys.argv[3:]:
    ser.reset_input_buffer()
    out = {}
    def ping():
        time.sleep(3)
        t = subprocess.run(['ping', '-n', '6', ip], capture_output=True, text=True).stdout
        m = re.search(r'Average = (\d+)ms', t)
        out['ping'] = m.group(1) if m else '?'
    th = threading.Thread(target=ping); th.start()
    b = b''
    try:
        r = urllib.request.urlopen(f'http://{ip}/stream?{query}', timeout=10)
        t = time.time()
        while time.time() - t < 12:
            b += r.read1(65536)
        dt = time.time() - t
        r.close()
        th.join()
        print(f'{query}: {b.count(b"--frame") / dt:.1f} pictures/s, {len(b) / 1024 / dt:.0f} KB/s, ping {out["ping"]} ms')
    except Exception as e:
        print(query, 'error:', e)
    time.sleep(1)
    lines = [l for l in ser.read(6000).decode('utf-8', 'replace').splitlines() if 'pictures/s' in l or 'E (' in l]
    print('    board:', lines[-1] if lines else '-')

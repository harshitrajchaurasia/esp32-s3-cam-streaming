"""Find where a factory firmware sets up its camera, to read the pin numbers.
python find_camera_setup.py <flash_backup.bin> <xtensa-esp32s3-elf-objdump.exe> <empty_work_folder>
Writes the disassembly to <work_folder>/irom.txt and prints the line numbers using camera messages.
Then read the instructions just BEFORE those lines (see ../TROUBLESHOOTING.md).
"""
import struct, subprocess, sys, re
fw, objdump, work = sys.argv[1:4]
b = open(fw, 'rb').read()
base = 0x10000
assert b[base] == 0xE9, 'no app image at 0x10000'
off, segs = base + 24, []
for _ in range(b[base + 1]):
    addr, n = struct.unpack_from('<II', b, off)
    segs.append((addr, b[off + 8:off + 8 + n]))
    off += 8 + n
strings = {}
for addr, data in segs:
    for text in (b'Camera init failed', b'camInit', b'Camera init\x00', b'EDGEHAX S3'):
        i = data.find(text)
        if i >= 0:
            s = data.rfind(b'\x00', 0, i) + 1
            strings[addr + s] = data[s:i + 24]
code = [(a, d) for a, d in segs if 0x42000000 <= a < 0x44000000]
caddr, cdata = code[0]
lits = {}
for v, t in strings.items():
    for i in range(0, len(cdata) - 3, 4):
        if struct.unpack_from('<I', cdata, i)[0] == v:
            lits[caddr + i] = t
print('string refs:', {hex(k): v for k, v in lits.items()})
open(work + '/irom.bin', 'wb').write(cdata)
out = subprocess.run([objdump, '-D', '-b', 'binary', '-m', 'xtensa', '--adjust-vma', hex(caddr), work + '/irom.bin'],
                     capture_output=True, text=True).stdout.splitlines()
open(work + '/irom.txt', 'w').write('\n'.join(out))
for i, line in enumerate(out):
    m = re.search(r'l32r\s+a\d+, (?:0x)?([0-9a-f]+)', line)
    if m and int(m.group(1), 16) in lits:
        print(i, lits[int(m.group(1), 16)], line.strip())

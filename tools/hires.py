"""Apple II hi-res helpers shared by the art generator and the test emulator."""
from PIL import Image

RGB = {
    'K': (0, 0, 0), 'W': (255, 255, 255),
    'V': (255, 68, 253), 'G': (20, 245, 60),
    'B': (20, 207, 253), 'O': (255, 106, 60),
}


def line_addr(y, page=0):
    """Address of the first byte of hi-res line y (page 0 = $2000, 1 = $4000)."""
    return 0x2000 + page * 0x2000 + (y & 7) * 0x400 + ((y >> 3) & 7) * 0x80 + (y >> 6) * 0x28


def render(mem, page=0, scale=3):
    """Approximate NTSC colour rendering of a hi-res page into a PIL image."""
    img = Image.new('RGB', (280, 192))
    px = img.load()
    for y in range(192):
        base = line_addr(y, page)
        bits = [0] * 282
        hi = [0] * 282
        for col in range(40):
            b = mem[base + col]
            for i in range(7):
                bits[col * 7 + i + 1] = (b >> i) & 1
                hi[col * 7 + i + 1] = b >> 7
        for x in range(280):
            i = x + 1
            if bits[i]:
                if bits[i - 1] or bits[i + 1]:
                    c = 'W'
                else:
                    c = ('VG', 'BO')[hi[i]][x & 1]
            elif bits[i - 1] and bits[i + 1]:
                c = ('VG', 'BO')[hi[i - 1]][(x - 1) & 1]
            else:
                c = 'K'
            px[x, y] = RGB[c]
    if scale != 1:
        img = img.resize((280 * scale, 192 * scale), Image.NEAREST)
    return img

#!/usr/bin/env python3
"""Writes a synthetic Live View image in the camera's format (640x426, bytes Y0 Y1 Cb Cr):
left half with sharp edges, right half with the same shapes out of focus, plus some noise.
    python3 gen_frame.py frame.raw"""
import random, sys
W, H = 640, 426

def luma():
    img = [[150] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            u, v = x % 320, y
            if 60 <= u < 140 and 60 <= v < 160: img[y][x] = 40                       # dark square
            elif (u - 230) ** 2 + (v - 110) ** 2 < 45 ** 2: img[y][x] = 220          # bright disc
            elif 40 <= u < 280 and 230 <= v < 360 and (u + v) % 40 < 14: img[y][x] = 70   # diagonal stripes
    return img

def blur(img, x0, r):
    for _ in range(2):
        for y in range(H):
            row = img[y][x0:]; n = len(row)
            img[y][x0:] = [sum(row[max(0, i - r):i + r + 1]) // (min(n, i + r + 1) - max(0, i - r)) for i in range(n)]
        cols = [[img[y][x] for y in range(H)] for x in range(x0, W)]
        for k, col in enumerate(cols):
            for y in range(H): img[y][x0 + k] = sum(col[max(0, y - r):y + r + 1]) // (min(H, y + r + 1) - max(0, y - r))
    return img

def frame(seed=1):
    rnd = random.Random(seed); img = blur(luma(), 320, 6); out = bytearray()
    for y in range(H):
        for x in range(0, W, 2): out += bytes((img[y][x] + rnd.randint(-1, 1), img[y][x + 1] + rnd.randint(-1, 1), 128, 128))
    return bytes(out)

if __name__ == '__main__': open(sys.argv[1], 'wb').write(frame())

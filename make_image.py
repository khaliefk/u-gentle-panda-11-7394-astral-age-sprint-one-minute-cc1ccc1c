#!/usr/bin/env python3
"""Render the eight shots of "Astral Age Sprint: One Minute of Star Magic".

Standard library only. Every pixel is drawn here: nebula skies, chrome
geometry, glowing sigils, crystals, and one original hooded traveller who
opens the pilot and returns for the last shot. Output is deterministic:
the same seed always writes the same PNG bytes.

Usage: python3 make_image.py [output_dir]   (default: scenes/)
"""
import binascii
import math
import os
import random
import struct
import sys
import zlib

W, H = 720, 1280

# 80s New Age palette: deep indigo space, airbrushed magenta and cyan,
# chrome highlights, warm gold for the traveller's star work.
SPACE_TOP = (7, 3, 31)
SPACE_MID = (27, 11, 61)
SPACE_LOW = (59, 17, 99)
MAGENTA = (255, 63, 164)
CYAN = (53, 224, 255)
VIOLET = (122, 77, 255)
GOLD = (255, 201, 77)
AMBER = (255, 170, 60)
CHROME_HI = (217, 230, 242)
CHROME_MID = (140, 160, 190)
CHROME_LO = (70, 84, 112)
CLOAK = (54, 32, 116)
CLOAK_DARK = (30, 16, 66)
CLOAK_LIT = (86, 54, 160)
SKIN = (232, 185, 143)
HAIR = (214, 222, 235)
GROUND = (12, 6, 30)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def set(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def blend(self, x, y, color, a):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i] = int(self.px[i] * (1 - a) + color[0] * a)
            self.px[i + 1] = int(self.px[i + 1] * (1 - a) + color[1] * a)
            self.px[i + 2] = int(self.px[i + 2] * (1 - a) + color[2] * a)

    def add(self, x, y, color, a):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i] = min(255, self.px[i] + int(color[0] * a))
            self.px[i + 1] = min(255, self.px[i + 1] + int(color[1] * a))
            self.px[i + 2] = min(255, self.px[i + 2] + int(color[2] * a))

    def sky(self, horizon=0.72):
        """Vertical space gradient, brighter toward the horizon."""
        hz = int(H * horizon)
        for y in range(H):
            if y < hz:
                t = y / max(1, hz)
                c = lerp(SPACE_TOP, SPACE_MID, t) if t < 0.55 else lerp(SPACE_MID, SPACE_LOW, (t - 0.55) / 0.45)
            else:
                t = (y - hz) / max(1, H - hz)
                c = lerp(SPACE_LOW, GROUND, t)
            row = bytes(c) * W
            self.px[y * W * 3:(y + 1) * W * 3] = row

    def nebula(self, cx, cy, r, color, strength=0.5):
        x0, x1 = max(0, cx - r), min(W, cx + r)
        y0, y1 = max(0, cy - r), min(H, cy + r)
        for y in range(y0, y1):
            dy = (y - cy) / r
            for x in range(x0, x1):
                dx = (x - cx) / r
                d2 = dx * dx + dy * dy
                if d2 < 1.0:
                    fall = (1.0 - d2) ** 2
                    self.add(x, y, color, strength * fall)

    def stars(self, rng, count, ymax=None, bright=1.0):
        ymax = H if ymax is None else ymax
        for _ in range(count):
            x = rng.randrange(W)
            y = rng.randrange(ymax)
            b = rng.uniform(0.35, 1.0) * bright
            c = (int(255 * b), int(255 * b), int(255 * b))
            self.set(x, y, c)
            if rng.random() < 0.12:
                r = rng.choice((3, 4, 5))
                for d in range(1, r + 1):
                    a = (1 - d / (r + 1)) * 0.7 * bright
                    self.add(x + d, y, (255, 255, 255), a)
                    self.add(x - d, y, (255, 255, 255), a)
                    self.add(x, y + d, (255, 255, 255), a)
                    self.add(x, y - d, (255, 255, 255), a)

    def disc(self, cx, cy, r, color):
        for y in range(max(0, cy - r), min(H, cy + r + 1)):
            dy = y - cy
            span = int(math.sqrt(max(0, r * r - dy * dy)))
            x0 = max(0, cx - span)
            x1 = min(W, cx + span + 1)
            i = (y * W + x0) * 3
            self.px[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def ellipse(self, cx, cy, rx, ry, color):
        for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
            t = (y - cy) / ry
            span = int(rx * math.sqrt(max(0.0, 1 - t * t)))
            x0 = max(0, cx - span)
            x1 = min(W, cx + span + 1)
            i = (y * W + x0) * 3
            self.px[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def ring(self, cx, cy, r, width, color, a=1.0):
        r0 = r - width / 2
        r1 = r + width / 2
        for y in range(max(0, int(cy - r1)), min(H, int(cy + r1) + 1)):
            for x in range(max(0, int(cx - r1)), min(W, int(cx + r1) + 1)):
                d = math.hypot(x - cx, y - cy)
                if r0 <= d <= r1:
                    if a >= 1.0:
                        self.set(x, y, color)
                    else:
                        self.blend(x, y, color, a)

    def glow_ring(self, cx, cy, r, color):
        for wdt, a in ((26, 0.10), (16, 0.18), (9, 0.35)):
            self.ring(cx, cy, r, wdt, color, a)
        self.ring(cx, cy, r, 4, color, 1.0)

    def poly(self, pts, color):
        ys = [p[1] for p in pts]
        y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    nodes.append(x1 + (y - yy1) / (yy2 - yy1) * (x2 - x1))
            nodes.sort()
            for k in range(0, len(nodes) - 1, 2):
                xa, xb = int(nodes[k]), int(nodes[k + 1])
                xa = max(0, xa)
                xb = min(W - 1, xb)
                if xb >= xa:
                    i = (y * W + xa) * 3
                    self.px[i:i + (xb - xa + 1) * 3] = bytes(color) * (xb - xa + 1)

    def line(self, x1, y1, x2, y2, color, width=3, a=1.0):
        steps = int(max(abs(x2 - x1), abs(y2 - y1))) + 1
        r = max(1, width // 2)
        for s in range(steps + 1):
            t = s / steps
            x = int(x1 + (x2 - x1) * t)
            y = int(y1 + (y2 - y1) * t)
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dy * dy <= r * r + 1:
                        if a >= 1.0:
                            self.set(x + dx, y + dy, color)
                        else:
                            self.blend(x + dx, y + dy, color, a)

    def sigil(self, cx, cy, r, color, rot=0.0, glyphs=12):
        """A glowing spell ring: two circles, spokes, and original glyphs."""
        self.glow_ring(cx, cy, r, color)
        self.ring(cx, cy, int(r * 0.82), 3, color, 0.9)
        for i in range(glyphs):
            ang = rot + i * 2 * math.pi / glyphs
            gx = int(cx + math.cos(ang) * r * 0.91)
            gy = int(cy + math.sin(ang) * r * 0.91)
            kind = i % 3
            if kind == 0:
                self.disc(gx, gy, 6, color)
            elif kind == 1:
                self.poly([(gx, gy - 9), (gx - 8, gy + 7), (gx + 8, gy + 7)], color)
            else:
                self.line(gx - 7, gy, gx + 7, gy, color, 3)
                self.line(gx, gy - 7, gx, gy + 7, color, 3)
        for i in range(6):
            ang = rot + i * math.pi / 3
            x1 = int(cx + math.cos(ang) * r * 0.30)
            y1 = int(cy + math.sin(ang) * r * 0.30)
            x2 = int(cx + math.cos(ang) * r * 0.80)
            y2 = int(cy + math.sin(ang) * r * 0.80)
            self.line(x1, y1, x2, y2, color, 3, 0.55)

    def planet(self, cx, cy, r, base, band, ringed=True):
        self.nebula(cx, cy, int(r * 1.7), base, 0.16)
        self.disc(cx, cy, r, base)
        for t, c in ((-0.45, band), (-0.1, lerp(base, band, 0.5)), (0.3, band), (0.62, lerp(base, (255, 255, 255), 0.25))):
            yy = int(cy + t * r)
            span = int(math.sqrt(max(0, r * r - (t * r) ** 2)) * 0.96)
            self.line(cx - span, yy, cx + span, yy, c, max(3, r // 14), 0.75)
        # terminator shadow on the right limb
        for y in range(max(0, cy - r), min(H, cy + r + 1)):
            dy = (y - cy) / r
            span = int(r * math.sqrt(max(0.0, 1 - dy * dy)))
            for x in range(cx + int(span * 0.35), min(W, cx + span)):
                self.blend(x, y, (5, 2, 20), 0.45)
        if ringed:
            for k in range(3):
                rx = int(r * (1.55 + k * 0.16))
                ry = int(r * 0.34)
                for ang_i in range(90):
                    ang = math.pi * (0.08 + 0.84 * ang_i / 89)
                    x = int(cx + math.cos(ang) * rx)
                    y = int(cy + math.sin(ang) * ry + r * 0.06)
                    self.blend(x, y, CHROME_HI, 0.75)
                    self.blend(x, y + 1, CHROME_HI, 0.5)

    def crystal(self, cx, base_y, h, wdt, color, hi):
        top = base_y - h
        self.poly([(cx - wdt, base_y), (cx - wdt // 2, top + h // 4), (cx, top), (cx + wdt // 2, top + h // 4), (cx + wdt, base_y)], color)
        self.poly([(cx, top), (cx + wdt // 2, top + h // 4), (cx + wdt, base_y), (cx, base_y)], hi)
        self.line(cx, top, cx, base_y, CHROME_HI, 2, 0.7)

    def pyramid(self, cx, base_y, wdt, h):
        apex = (cx, base_y - h)
        self.poly([(cx - wdt, base_y), apex, (cx, base_y)], CHROME_LO)
        self.poly([apex, (cx + wdt, base_y), (cx, base_y)], CHROME_MID)
        self.poly([apex, (cx + int(wdt * 0.45), base_y - int(h * 0.35)), (cx, base_y)], CHROME_HI)
        self.line(cx - wdt, base_y, apex[0], apex[1], CYAN, 3, 0.8)
        self.line(apex[0], apex[1], cx + wdt, base_y, MAGENTA, 3, 0.8)
        self.disc(cx, base_y - h - 14, 9, GOLD)
        # a lit doorway and steps at the base
        dw = max(10, wdt // 9)
        dh = max(18, h // 5)
        self.nebula(cx, base_y - dh // 2, dw * 3, GOLD, 0.35)
        self.poly([(cx - dw, base_y), (cx, base_y - dh), (cx + dw, base_y)], GOLD)
        self.line(cx - wdt // 2, base_y + 10, cx + wdt // 2, base_y + 10, CHROME_MID, 3, 0.7)

    def crescent(self, cx, cy, r, color):
        pts = []
        for i in range(25):
            ang = math.radians(-115 + 230 * i / 24)
            pts.append((int(cx + math.cos(ang) * r), int(cy + math.sin(ang) * r)))
        for i in range(24, -1, -1):
            ang = math.radians(-115 + 230 * i / 24)
            pts.append((int(cx + r * 0.42 + math.cos(ang) * r * 0.82), int(cy + math.sin(ang) * r * 0.82)))
        self.poly(pts, color)

    def ground_circle(self, cx, cy, rx, color=GOLD):
        """A spell circle lying on the ground, seen in perspective."""
        ry = max(8, rx // 5)
        for rr, col, a in ((rx, color, 0.95), (int(rx * 0.8), CYAN, 0.8), (int(rx * 0.55), color, 0.6)):
            for i in range(120):
                ang = 2 * math.pi * i / 120
                x = int(cx + math.cos(ang) * rr)
                y = int(cy + math.sin(ang) * rr * ry / rx)
                self.blend(x, y, col, a)
                self.blend(x, y + 1, col, a * 0.6)
        for i in range(12):
            ang = 2 * math.pi * i / 12
            x = int(cx + math.cos(ang) * rx * 0.9)
            y = int(cy + math.sin(ang) * rx * 0.9 * ry / rx)
            self.disc(x, y, 3, color)

    def traveller(self, cx, ground_y, h, rng, face=False, staff=True, float_y=0):
        """The Star Cartographer: pointed violet hood, gold-trimmed robe,
        crescent staff, amber eyes. face=True drops the hood for the reveal."""
        gy = ground_y - float_y
        top = gy - h
        u = h / 100.0  # one percent of height
        shoulder_y = int(top + 27 * u)
        sh_w = int(19 * u)
        hem_w = int(27 * u)
        sx = cx + int(30 * u)
        # staff: dark shaft, gold crescent cradling a cyan crystal
        if staff:
            self.line(sx, int(gy - 1 * u), sx, int(top + 9 * u), (96, 74, 42), max(4, int(1.4 * u)))
            cy_top = int(top + 5 * u)
            self.nebula(sx, cy_top, int(9 * u), CYAN, 0.35)
            self.crescent(sx - int(1 * u), cy_top, int(5.2 * u), GOLD)
            self.poly([(sx + int(2.2 * u), cy_top - int(4.4 * u)), (sx + int(4.6 * u), cy_top), (sx + int(2.2 * u), cy_top + int(4.4 * u)), (sx, cy_top)], CYAN)
            self.poly([(sx + int(2.2 * u), cy_top - int(4.4 * u)), (sx + int(4.6 * u), cy_top), (sx + int(2.2 * u), cy_top + int(4.4 * u))], CHROME_HI)
        # cloak with a flowing, pointed hem
        hem = [(cx - hem_w, int(gy - 2 * u)), (cx - int(13 * u), int(gy)), (cx, int(gy - 3 * u)),
               (cx + int(13 * u), int(gy)), (cx + hem_w, int(gy - 2 * u))]
        self.poly([(cx - sh_w, shoulder_y), (cx + sh_w, shoulder_y)] + hem[::-1], CLOAK)
        self.poly([(cx, shoulder_y), (cx + sh_w, shoulder_y), (cx + hem_w, int(gy - 2 * u)), (cx + int(13 * u), int(gy)), (cx, int(gy - 3 * u))], CLOAK_DARK)
        # lit inner robe panel with gold trim
        self.poly([(cx - int(6 * u), int(top + 30 * u)), (cx + int(6 * u), int(top + 30 * u)),
                   (cx + int(10 * u), int(gy - 2 * u)), (cx - int(10 * u), int(gy - 2 * u))], CLOAK_LIT)
        self.line(cx - int(6 * u), int(top + 30 * u), cx - int(10 * u), int(gy - 2 * u), GOLD, max(2, int(0.7 * u)), 0.9)
        self.line(cx + int(6 * u), int(top + 30 * u), cx + int(10 * u), int(gy - 2 * u), GOLD, max(2, int(0.7 * u)), 0.9)
        # cloak folds
        for fx, a in ((-16, 0.5), (-9, 0.35), (14, 0.45), (20, 0.3)):
            self.line(cx + int(fx * u * 0.55), int(top + 55 * u), cx + int(fx * u), int(gy - 3 * u), (12, 6, 34), max(2, int(0.8 * u)), a)
        # rim light on the outer edges
        self.line(cx - sh_w, shoulder_y, cx - hem_w, int(gy - 2 * u), CYAN, max(3, int(0.9 * u)), 0.9)
        self.line(cx + sh_w, shoulder_y, cx + hem_w, int(gy - 2 * u), MAGENTA, max(3, int(0.9 * u)), 0.9)
        # sleeves: left arm hangs, right arm reaches to the staff grip
        self.poly([(cx - sh_w, shoulder_y), (cx - int(26 * u), int(top + 52 * u)), (cx - int(19 * u), int(top + 58 * u)), (cx - int(13 * u), int(top + 34 * u))], CLOAK_DARK)
        self.line(cx - int(26 * u), int(top + 52 * u), cx - int(19 * u), int(top + 58 * u), GOLD, max(2, int(0.8 * u)))
        self.disc(cx - int(21 * u), int(top + 59 * u), max(3, int(1.8 * u)), SKIN)
        grip_y = int(top + 46 * u)
        self.poly([(cx + sh_w, shoulder_y), (sx - int(2 * u), grip_y + int(3 * u)), (sx - int(4 * u), grip_y - int(4 * u)), (cx + int(12 * u), int(top + 34 * u))], CLOAK_DARK)
        self.disc(sx - int(1 * u), grip_y, max(3, int(1.9 * u)), SKIN)
        # belt with a star buckle
        belt_y = int(top + 60 * u)
        bw = int(22 * u)
        self.line(cx - bw, belt_y, cx + bw, belt_y, (70, 48, 20), max(3, int(1.6 * u)))
        self.disc(cx, belt_y, max(3, int(2.0 * u)), GOLD)
        # four-point star pendant on the chest
        py = int(top + 39 * u)
        self.nebula(cx, py, int(6 * u), GOLD, 0.45)
        pr = int(3.4 * u)
        self.poly([(cx, py - pr), (cx + pr // 3, py - pr // 3), (cx + pr, py), (cx + pr // 3, py + pr // 3),
                   (cx, py + pr), (cx - pr // 3, py + pr // 3), (cx - pr, py), (cx - pr // 3, py - pr // 3)], GOLD)
        # gold star-work on the cloak
        for _ in range(30):
            t = rng.random()
            y = int(shoulder_y + t * (gy - shoulder_y))
            half = int(sh_w + (hem_w - sh_w) * t) - 8
            x = cx + rng.randint(-half, half)
            if abs(x - cx) > int(11 * u):
                self.disc(x, y, rng.choice((2, 2, 3)), GOLD)
        if face:
            # hood fallen behind the shoulders
            self.ellipse(cx, int(top + 25 * u), int(17 * u), int(9 * u), CLOAK_DARK)
            self.poly([(cx + int(8 * u), int(top + 20 * u)), (cx + int(20 * u), int(top + 30 * u)), (cx + int(10 * u), int(top + 33 * u))], CLOAK_DARK)
            hair = (186, 196, 218)
            # side locks first, then the hair mass and face
            self.poly([(cx - int(10 * u), int(top + 8 * u)), (cx - int(13 * u), int(top + 30 * u)), (cx - int(7 * u), int(top + 32 * u)), (cx - int(6 * u), int(top + 12 * u))], hair)
            self.poly([(cx + int(10 * u), int(top + 8 * u)), (cx + int(13 * u), int(top + 30 * u)), (cx + int(7 * u), int(top + 32 * u)), (cx + int(6 * u), int(top + 12 * u))], hair)
            self.ellipse(cx, int(top + 14 * u), int(10.5 * u), int(12.5 * u), hair)
            self.ellipse(cx, int(top + 16 * u), int(8.2 * u), int(10.2 * u), SKIN)
            # centre-parted fringe
            self.poly([(cx - int(10 * u), int(top + 13 * u)), (cx - int(6 * u), int(top + 4 * u)), (cx, int(top + 7 * u)), (cx - int(2 * u), int(top + 11 * u)), (cx - int(8 * u), int(top + 10 * u))], hair)
            self.poly([(cx + int(10 * u), int(top + 13 * u)), (cx + int(6 * u), int(top + 4 * u)), (cx, int(top + 7 * u)), (cx + int(2 * u), int(top + 11 * u)), (cx + int(8 * u), int(top + 10 * u))], hair)
            for sgn in (-1, 1):
                ex = cx + sgn * int(3.6 * u)
                ey = int(top + 16.5 * u)
                self.nebula(ex, ey, int(2.4 * u), AMBER, 0.5)
                self.ellipse(ex, ey, max(3, int(1.9 * u)), max(2, int(1.2 * u)), AMBER)
                self.disc(ex, ey, max(2, int(0.7 * u)), (30, 16, 4))
                self.line(ex - int(1.9 * u), ey - int(1.5 * u), ex + int(1.9 * u), ey - int(1.5 * u), (70, 46, 34), 2)
                self.line(ex - int(2.0 * u), int(top + 13.4 * u), ex + int(2.0 * u), int(top + 13.1 * u), (140, 124, 140), 2)
            self.line(cx, int(top + 18 * u), cx - int(0.8 * u), int(top + 20.5 * u), (190, 130, 100), 2)
            my = int(top + 22.6 * u)
            self.line(cx - int(1.8 * u), my, cx, my + int(0.7 * u), (160, 84, 74), 2)
            self.line(cx, my + int(0.7 * u), cx + int(1.8 * u), my, (160, 84, 74), 2)
            # gold circlet with a cyan gem
            for i in range(17):
                ang = math.radians(195 + 150 * i / 16)
                x = int(cx + math.cos(ang) * 9.4 * u)
                y = int(top + 14 * u + math.sin(ang) * 11.4 * u)
                self.disc(x, y, max(2, int(0.6 * u)), GOLD)
            self.disc(cx, int(top + 6.4 * u), max(3, int(1.1 * u)), CYAN)
            return (cx, int(top + 15 * u))
        # pointed hood with a shadowed face and almond amber eyes
        self.poly([(cx, int(top + 1 * u)), (cx - int(7 * u), int(top + 6 * u)), (cx - int(12.5 * u), int(top + 16 * u)),
                   (cx - int(15 * u), int(top + 27 * u)), (cx + int(15 * u), int(top + 27 * u)),
                   (cx + int(12.5 * u), int(top + 16 * u)), (cx + int(7 * u), int(top + 6 * u))], CLOAK)
        self.poly([(cx, int(top + 1 * u)), (cx + int(7 * u), int(top + 6 * u)), (cx + int(12.5 * u), int(top + 16 * u)),
                   (cx + int(15 * u), int(top + 27 * u)), (cx, int(top + 27 * u))], CLOAK_DARK)
        self.ellipse(cx, int(top + 16 * u), int(8.4 * u), int(10.4 * u), (9, 4, 24))
        self.line(cx, int(top + 1 * u), cx - int(12.5 * u), int(top + 16 * u), CYAN, max(2, int(0.7 * u)), 0.85)
        self.line(cx, int(top + 1 * u), cx + int(12.5 * u), int(top + 16 * u), MAGENTA, max(2, int(0.7 * u)), 0.85)
        for sgn in (-1, 1):
            ex = cx + sgn * int(3.8 * u)
            ey = int(top + 15.5 * u)
            self.nebula(ex, ey, int(2.6 * u), AMBER, 0.55)
            self.ellipse(ex, ey, max(3, int(2.0 * u)), max(2, int(1.1 * u)), AMBER)
        self.disc(cx, int(top + 7.5 * u), max(2, int(0.9 * u)), GOLD)
        return (cx, int(top + 15 * u))

    def hill(self, base_y, amp, color, rng):
        pts = [(0, H)]
        x = 0
        while x < W:
            pts.append((x, base_y - int(rng.uniform(0, amp))))
            x += rng.randint(60, 130)
        pts.append((W, base_y - int(rng.uniform(0, amp))))
        pts.append((W, H))
        self.poly(pts, color)

    def save(self, path):
        raw = bytearray()
        stride = W * 3
        for y in range(H):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]
        comp = zlib.compress(bytes(raw), 6)

        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF)

        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", comp)
        png += chunk(b"IEND", b"")
        with open(path, "wb") as f:
            f.write(png)
        return len(png)


def scene1():
    """Opening: the traveller fills the frame under a great sigil."""
    c = Canvas()
    rng = random.Random(101)
    c.sky(0.78)
    c.nebula(150, 300, 300, MAGENTA, 0.30)
    c.nebula(580, 520, 280, CYAN, 0.22)
    c.nebula(360, 150, 240, VIOLET, 0.25)
    c.stars(rng, 420, 1000)
    c.planet(120, 170, 62, (90, 60, 180), MAGENTA)
    c.sigil(360, 360, 250, GOLD, rot=0.3)
    c.sigil(360, 360, 140, CYAN, rot=1.1, glyphs=8)
    c.hill(1080, 40, GROUND, rng)
    c.ground_circle(360, 1215, 240)
    c.crystal(56, 1260, 170, 22, VIOLET, CYAN)
    c.crystal(668, 1265, 150, 20, (60, 40, 160), MAGENTA)
    c.traveller(360, 1215, 820, rng)
    return c


def scene2():
    """The chrome pyramid valley; the traveller is small, the road is lit."""
    c = Canvas()
    rng = random.Random(202)
    c.sky(0.62)
    c.nebula(560, 220, 260, MAGENTA, 0.28)
    c.nebula(140, 420, 240, VIOLET, 0.25)
    c.stars(rng, 380, 800)
    c.planet(600, 150, 48, (60, 120, 200), CYAN)
    c.pyramid(360, 780, 265, 350)
    c.crystal(84, 900, 340, 38, VIOLET, CYAN)
    c.crystal(156, 920, 220, 28, (60, 40, 160), MAGENTA)
    c.crystal(638, 900, 360, 40, VIOLET, CYAN)
    c.crystal(564, 925, 210, 26, (60, 40, 160), GOLD)
    c.hill(870, 26, GROUND, rng)
    c.nebula(360, 1080, 300, VIOLET, 0.14)
    c.poly([(308, 1280), (412, 1280), (378, 820), (342, 820)], lerp(GOLD, GROUND, 0.45))
    c.ground_circle(360, 1185, 150)
    c.traveller(360, 1180, 370, rng)
    return c


def scene3():
    """First spell: twin sigils ignite around the staff crystal."""
    c = Canvas()
    rng = random.Random(303)
    c.sky(0.8)
    c.nebula(360, 420, 340, VIOLET, 0.30)
    c.nebula(120, 700, 220, MAGENTA, 0.22)
    c.nebula(610, 300, 200, CYAN, 0.20)
    c.stars(rng, 460, 1050)
    # spiral of star motes
    for i in range(90):
        t = i / 90
        ang = t * 5.2 * math.pi
        r = 40 + t * 300
        x = int(360 + math.cos(ang) * r)
        y = int(430 + math.sin(ang) * r * 0.9)
        c.disc(x, y, 3 if i % 3 else 5, GOLD if i % 2 else CYAN)
    c.sigil(410, 410, 205, CYAN, rot=0.7)
    c.sigil(410, 410, 118, GOLD, rot=2.0, glyphs=8)
    c.hill(1100, 34, GROUND, rng)
    c.ground_circle(300, 1210, 210, CYAN)
    c.crystal(70, 1255, 140, 20, VIOLET, GOLD)
    c.traveller(300, 1205, 670, rng)
    return c


def scene4():
    """Inside the chrome temple: columns, floating crystals, round window."""
    c = Canvas()
    rng = random.Random(404)
    c.sky(0.9)
    c.nebula(360, 380, 300, VIOLET, 0.20)
    c.stars(rng, 200, 700, bright=0.7)
    c.ring(360, 360, 205, 14, CHROME_MID, 1.0)
    c.ring(360, 360, 185, 5, GOLD, 0.9)
    c.planet(360, 360, 130, (70, 50, 170), CYAN)
    for x in (60, 660):
        c.poly([(x - 34, 1280), (x - 34, 240), (x + 34, 240), (x + 34, 1280)], CHROME_LO)
        c.poly([(x - 34, 240), (x, 240), (x, 1280), (x - 34, 1280)], CHROME_MID)
        c.line(x - 34, 240, x - 34, 1280, CYAN, 3, 0.8)
        c.poly([(x - 52, 240), (x + 52, 240), (x + 34, 190), (x - 34, 190)], CHROME_HI)
    for (x, y, s, col) in ((150, 620, 70, CYAN), (575, 560, 84, MAGENTA), (185, 800, 52, GOLD), (545, 790, 58, CYAN)):
        c.nebula(x, y, s, col, 0.3)
        c.poly([(x, y - s), (x - s // 2, y), (x, y + s), (x + s // 2, y)], col)
        c.poly([(x, y - s), (x + s // 2, y), (x, y + s)], CHROME_HI)
    c.poly([(0, 1280), (720, 1280), (560, 1080), (160, 1080)], lerp(CHROME_LO, GROUND, 0.4))
    c.ground_circle(360, 1215, 190)
    c.traveller(360, 1210, 560, rng)
    return c


def scene5():
    """The astral sea: twin moons over a chrome causeway."""
    c = Canvas()
    rng = random.Random(505)
    c.sky(0.52)
    c.nebula(200, 240, 260, MAGENTA, 0.26)
    c.nebula(540, 330, 240, CYAN, 0.20)
    c.stars(rng, 400, 660)
    c.disc(180, 200, 74, (240, 220, 190))
    c.disc(205, 185, 62, SPACE_MID)
    c.planet(545, 250, 84, (50, 140, 190), GOLD)
    # sea
    for y in range(665, H):
        t = (y - 665) / (H - 665)
        col = lerp((16, 30, 80), (6, 6, 30), t)
        i = y * W * 3
        c.px[i:i + W * 3] = bytes(col) * W
    for _ in range(70):
        x = rng.randrange(W)
        y = rng.randint(690, 1240)
        ln = rng.randint(14, 52)
        col = rng.choice((CYAN, MAGENTA, GOLD, CHROME_HI))
        c.line(x, y, x + ln, y, col, 2, rng.uniform(0.2, 0.55))
    # moonlight columns under the crescent and the planet
    for mx, col in ((180, (240, 220, 190)), (545, CYAN)):
        for i in range(26):
            y = 690 + i * 22 + rng.randint(-4, 4)
            half = 16 + i * 2
            x = mx + rng.randint(-half, half)
            c.line(x - rng.randint(8, 26), y, x + rng.randint(8, 26), y, col, 3, 0.5)
    c.poly([(245, 1280), (475, 1280), (388, 695), (332, 695)], CHROME_LO)
    c.poly([(360, 1280), (475, 1280), (388, 695), (360, 695)], CHROME_MID)
    c.line(245, 1280, 332, 695, CYAN, 3, 0.85)
    c.line(475, 1280, 388, 695, MAGENTA, 3, 0.85)
    c.ground_circle(360, 1145, 130, CYAN)
    c.traveller(360, 1140, 520, rng)
    return c


def scene6():
    """The glyph ring: an original zodiac of triangles, crosses and dots."""
    c = Canvas()
    rng = random.Random(606)
    c.sky(0.76)
    c.nebula(360, 380, 330, VIOLET, 0.24)
    c.nebula(110, 650, 200, MAGENTA, 0.18)
    c.stars(rng, 520, 1000)
    # constellation
    pts = [(120, 180), (210, 130), (300, 200), (410, 120), (520, 190), (610, 140)]
    for i in range(len(pts) - 1):
        c.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], CYAN, 2, 0.5)
    for (x, y) in pts:
        c.disc(x, y, 5, (255, 255, 255))
    c.sigil(360, 470, 290, GOLD, rot=0.15, glyphs=12)
    c.sigil(360, 470, 205, MAGENTA, rot=0.9, glyphs=12)
    c.disc(360, 470, 26, GOLD)
    c.hill(1030, 60, GROUND, rng)
    c.ground_circle(360, 1185, 170)
    c.crystal(80, 1240, 150, 20, VIOLET, CYAN)
    c.crystal(645, 1250, 130, 18, (60, 40, 160), GOLD)
    c.traveller(360, 1180, 440, rng)
    return c


def scene7():
    """Levitation: the cloak opens into nebula, sigils orbit the traveller."""
    c = Canvas()
    rng = random.Random(707)
    c.sky(0.85)
    c.nebula(360, 560, 360, MAGENTA, 0.30)
    c.nebula(360, 560, 260, VIOLET, 0.30)
    c.nebula(130, 250, 190, CYAN, 0.18)
    c.stars(rng, 480, 1100)
    for i in range(12):
        ang = i * math.pi / 6
        x2 = int(360 + math.cos(ang) * 340)
        y2 = int(560 + math.sin(ang) * 340)
        c.line(360, 560, x2, y2, GOLD, 3, 0.28)
    for (x, y, r, col) in ((120, 330, 52, CYAN), (600, 300, 62, GOLD), (140, 760, 44, GOLD), (590, 780, 54, CYAN)):
        c.sigil(x, y, r, col, rot=x / 100.0, glyphs=6)
    c.hill(1160, 30, GROUND, rng)
    c.ground_circle(360, 1175, 230)
    c.traveller(360, 1130, 670, rng, float_y=165)
    return c


def scene8():
    """Finale: the hood comes down. The cartographer, remembered."""
    c = Canvas()
    rng = random.Random(808)
    c.sky(0.8)
    c.nebula(150, 320, 280, CYAN, 0.22)
    c.nebula(580, 480, 280, MAGENTA, 0.24)
    c.nebula(360, 160, 220, VIOLET, 0.22)
    c.stars(rng, 440, 1000)
    c.planet(360, 298, 190, (80, 55, 175), GOLD)
    c.sigil(360, 298, 262, GOLD, rot=0.5)
    c.hill(1090, 36, GROUND, rng)
    c.ground_circle(360, 1225, 250)
    c.crystal(60, 1260, 160, 22, VIOLET, CYAN)
    c.crystal(664, 1265, 140, 20, (60, 40, 160), MAGENTA)
    c.traveller(360, 1220, 880, rng, face=True)
    return c


SCENES = [scene1, scene2, scene3, scene4, scene5, scene6, scene7, scene8]


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "scenes")
    os.makedirs(out_dir, exist_ok=True)
    for i, fn in enumerate(SCENES):
        path = os.path.join(out_dir, "scene-%d.png" % i)
        size = fn().save(path)
        print("%s %d bytes" % (path, size))


if __name__ == "__main__":
    main()

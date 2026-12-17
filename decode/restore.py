"""Estimate linear camera motion from a central crop, without a master or key."""
import cv2
import numpy as np


def motion(gray):
    h, w = gray.shape
    size = min(h, w, 1024) // 32 * 32
    if size < 256:
        return None
    y, x = (h - size) // 2, (w - size) // 2
    patch = gray[y:y+size, x:x+size].astype(np.float32)
    patch -= cv2.GaussianBlur(patch, (0, 0), 4)
    patch *= cv2.createHanningWindow((size, size), cv2.CV_32F)
    spectrum = cv2.dft(patch, flags=cv2.DFT_COMPLEX_OUTPUT)
    power = (spectrum ** 2).sum(-1)
    # A line spread creates a negative peak in the real cepstrum.
    logs = cv2.merge((np.log1p(power), np.zeros_like(power)))
    cep = cv2.idft(logs, flags=cv2.DFT_SCALE | cv2.DFT_REAL_OUTPUT)
    patch = np.roll(cep, (26, 26), axis=(0, 1))[26:51, 2:51]
    yy, xx = np.indices(patch.shape)
    distance = np.hypot(xx - 24, yy)
    valid = (distance >= 6) & (distance <= 24)
    y, x = np.unravel_index(np.where(valid, patch, np.inf).argmin(), patch.shape)
    if patch[y, x] > -.055:
        return None
    return int(x - 24), int(y)


def deblur(gray, dx, dy):
    """Regularized inverse of a symmetric motion kernel in bounded memory."""
    length = int(round(np.hypot(dx, dy))) | 1
    mid = length // 2
    line = np.zeros((length, length), np.float32)
    line[mid] = 1
    angle = -np.degrees(np.arctan2(dy, dx))
    matrix = cv2.getRotationMatrix2D((mid, mid), angle, 1)
    kernel = cv2.warpAffine(line, matrix, line.shape)
    kernel /= kernel.sum()
    size, pad = 1024, 64
    spread = np.zeros((size, size), np.float32)
    spread[:length, :length] = kernel
    transfer = cv2.dft(np.roll(spread, (-mid, -mid), axis=(0, 1)),
                       flags=cv2.DFT_COMPLEX_OUTPUT)[:, :, 0]
    reg = .008
    inverse = (1 + reg) * transfer / (transfer ** 2 + reg)
    # Discard boundaries affected by circular convolution.
    out = np.empty_like(gray)
    step = size - 2 * pad
    h, w = gray.shape
    for y in range(0, h, step):
        for x in range(0, w, step):
            tile = gray[max(0, y-pad):y+step+pad, max(0, x-pad):x+step+pad]
            top, left = max(0, pad-y), max(0, pad-x)
            padded = cv2.copyMakeBorder(tile, top, size-top-tile.shape[0], left,
                                         size-left-tile.shape[1], cv2.BORDER_REFLECT)
            f = cv2.dft(padded.astype(np.float32), flags=cv2.DFT_COMPLEX_OUTPUT)
            restored = cv2.idft(f * inverse[:, :, None], flags=cv2.DFT_SCALE | cv2.DFT_REAL_OUTPUT)
            target = out[y:y+step, x:x+step]
            target[:] = np.clip(restored[pad:pad+target.shape[0], pad:pad+target.shape[1]], 0, 255)
    return out

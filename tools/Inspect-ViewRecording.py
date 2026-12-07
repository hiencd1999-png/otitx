"""Decode a recorded scrcpy stream to inspect its actual frame output."""
import sys
from pathlib import Path
import cv2

path = Path(sys.argv[1])
video = cv2.VideoCapture(str(path))
count = 0
last = None
while True:
    ok, frame = video.read()
    if not ok:
        break
    last = frame
    count += 1
video.release()
if last is None:
    raise RuntimeError('Recording contains no decodable frames')
output = path.with_suffix('.last-frame.png')
cv2.imwrite(str(output), last)
print(f'frames={count}, size={last.shape[1]}x{last.shape[0]}, image={output}')

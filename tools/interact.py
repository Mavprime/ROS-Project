#!/usr/bin/env python3
"""Offline English tasks and natural hand motions for the simulated Go2."""
import argparse
from collections import deque
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import subprocess
import sys
import time
import wave

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'build/interaction'
sys.path.insert(0, str(DATA / 'packages'))


def intent(text):
    words = set(text.split())
    if words & {"not", "don't", "never", "wrong", "blue", "green", "yellow", "stop"}:
        return None
    if words & {'stairs', 'staircase', 'steps', 'across', 'behind'}:
        return None
    closer = 'ball' in words and words & {'closer', 'nearer', 'here'} and words & {
        'bring', 'put', 'place', 'move', 'carry', 'get', 'pick'}
    pick = 'ball' in words and words & {'get', 'fetch', 'grasp', 'lift', 'pick', 'grab', 'collect', 'retrieve'}
    maze = words & {'finish', 'exit', 'maze', 'goal'} and words & {
        'go', 'find', 'take', 'navigate', 'reach', 'solve', 'cross', 'guide', 'through'}
    if (pick or closer) and maze:
        return None
    if closer:
        return 'bring'
    if pick:
        return 'pick'
    if maze:
        return 'maze'
    if words & {'crouch', 'lower', 'duck'}:
        return 'crouch'
    if words & {'stand', 'rise'}:
        return 'stand'


@lru_cache(maxsize=1)
def speech_model():
    import vosk
    vosk.SetLogLevel(-1)
    return vosk.Model(str(DATA / 'vosk-model-small-en-us-0.15'))


def voice(pcm):
    import vosk
    recognizer = vosk.KaldiRecognizer(speech_model(), 16000)
    parts = []
    for i in range(0, len(pcm), 8000):
        if recognizer.AcceptWaveform(pcm[i:i+8000]):
            parts.append(json.loads(recognizer.Result())['text'])
    parts.append(json.loads(recognizer.FinalResult())['text'])
    text = ' '.join(parts).strip()
    return text, intent(text)


class Gestures:
    def __init__(self):
        import mediapipe as mp
        self.hands = mp.solutions.hands.Hands(max_num_hands=1, min_detection_confidence=0.4)
        self.points = deque()

    def frame(self, bgr, now):
        import cv2
        found = self.hands.process(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).multi_hand_landmarks
        if not found:
            return 'No hand', None
        p = found[0].landmark[9]
        pts = self.points
        if pts and now - pts[-1][0] > 0.45:
            pts.clear()
        pts.append((now, p.x, p.y))
        while now - pts[0][0] > 1.8:
            pts.popleft()
        if len(pts) < 5:
            return 'Tracking', None
        xs = [x for _, x, _ in pts]
        ys = [y for _, _, y in pts]
        width, height = max(xs)-min(xs), max(ys)-min(ys)
        dy = ys[-1]-ys[0]
        if abs(dy) > max(0.22, 1.5*width):
            pts.clear()
            return ('Hand raised', 'stand') if dy < 0 else ('Hand lowered', 'crouch')
        # A wave needs a lateral sweep and a return, not a single swipe.
        if width > max(0.13, 1.4*height) and (
                max(xs)-max(xs[0], xs[-1]) > 0.10 or min(xs[0], xs[-1])-min(xs) > 0.10):
            pts.clear()
            return 'Wave', 'approach'
        return 'Tracking', None


def execute(action):
    if action in ('pick', 'bring', 'maze'):
        args = ['maze.py'] if action == 'maze' else [
            'pick_ball.py', '--ros-args', '-p', 'use_sim_time:=true']
        if action == 'bring':
            args.extend(['-p', 'bring_closer:=true'])
        subprocess.run(['ros2', 'run', 'me332_go2', *args], check=True)
        return
    import rclpy
    from geometry_msgs.msg import Pose, Twist
    rclpy.init()
    node = rclpy.create_node('hand_command')
    move = action == 'approach'
    pub = (node.create_publisher(Twist, '/cmd_vel', 1) if move
           else node.create_publisher(Pose, '/body_pose', 1))
    deadline = time.monotonic() + 4
    try:
        while not pub.get_subscription_count():
            if time.monotonic() > deadline:
                raise TimeoutError('No CHAMP subscriber')
            time.sleep(0.05)
        msg = Twist() if move else Pose()
        if move:
            msg.linear.x = 0.14
        else:
            msg.position.z = -0.055 if action == 'crouch' else 0.0
            msg.orientation.w = 1.0
        for _ in range(30 if move else 5):
            pub.publish(msg)
            time.sleep(0.05)
    finally:
        if move:
            for _ in range(4):
                pub.publish(Twist())
                time.sleep(0.05)
        node.destroy_node()
        rclpy.try_shutdown()


def dispatch(result, dry):
    label, action = result
    print(f'{label!r} -> {action}', flush=True)
    if action and not dry:
        execute(action)
    return f'{label} / {action or "no action"}'


def serve(dry):
    import cv2
    import numpy as np
    gestures = Gestures()
    speech_model()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, msg, mime='text/plain'):
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('X-Frame-Options', 'DENY')
            self.end_headers()
            self.wfile.write(msg.encode())

        def do_GET(self):
            self.reply(200, (HERE / 'interact.html').read_text(), 'text/html; charset=utf-8')

        def do_POST(self):
            size = int(self.headers.get('Content-Length', 0))
            if (self.headers.get('Origin') != 'http://localhost:8765' or
                    self.headers.get('X-Go2') != '1' or not 0 < size <= 400000):
                return self.reply(403, 'Use http://localhost:8765')
            data = self.rfile.read(size)
            try:
                if self.path == '/voice':
                    gestures.points.clear()
                    result = voice(data)
                elif self.path == '/hand':
                    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                    result = gestures.frame(img, time.monotonic())
                    if not result[1]:
                        return self.reply(200, result[0])
                else:
                    return self.reply(404, 'Unknown input')
                message = dispatch(result, dry)
                self.reply(200, message)
            except Exception as exc:
                self.reply(500, str(exc))

    print('Open http://localhost:8765', flush=True)
    HTTPServer(('127.0.0.1', 8765), Handler).serve_forever()


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--wav')
    source.add_argument('--video')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if args.wav:
        with wave.open(args.wav) as f:
            if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, 16000):
                parser.error('Use 16 kHz mono PCM16')
            result = voice(f.readframes(f.getnframes()))
    elif args.video:
        import cv2
        reader = cv2.VideoCapture(args.video)
        fps = reader.get(cv2.CAP_PROP_FPS)
        gestures = Gestures()
        result = ('No gesture', None)
        for i in range(int(reader.get(cv2.CAP_PROP_FRAME_COUNT))):
            ok, bgr = reader.read()
            if not ok:
                break
            if i % max(1, round(fps/8)) == 0:
                result = gestures.frame(bgr, i/fps)
                if result[1]:
                    print(f'Frame {i}')
                    break
    else:
        return serve(args.dry_run)
    dispatch(result, args.dry_run)
    if not result[1]:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

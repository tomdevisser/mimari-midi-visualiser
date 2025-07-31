import pygame
import sys
import argparse
import os
import subprocess

import mido

def load_midi_notes(filename):
  mid = mido.MidiFile(filename)
  notes = []
  time = 0
  ongoing = {}

  for msg in mid:
    time += msg.time
    if msg.type == 'note_on' and msg.velocity > 0:
      ongoing[msg.note] = time
    elif (msg.type == 'note_off') or (msg.type == 'note_on' and msg.velocity == 0):
      if msg.note in ongoing:
        start = ongoing.pop(msg.note)
        duration = time - start
        notes.append({
          "note_number": msg.note,
          "start_time": start,
          "duration": duration
        })
  return notes

parser = argparse.ArgumentParser(description="Piano visualizer")
parser.add_argument('--preview', action='store_true', help='Run in preview mode without exporting video')
args = parser.parse_args()

pygame.init()

WIDTH, HEIGHT = 1280, 720
FPS = 30

NUM_WHITE_KEYS = 36
available_width = WIDTH - 40
PADDING = 20
WHITE_KEY_WIDTH = available_width // NUM_WHITE_KEYS
WHITE_KEY_HEIGHT = int(HEIGHT * 0.20)
white_keys = []

BLACK_KEY_PATTERN = [1, 1, 0, 1, 1, 1, 0]
black_keys = []

for i in range(NUM_WHITE_KEYS):
  x = 20 + i * WHITE_KEY_WIDTH
  y = HEIGHT - WHITE_KEY_HEIGHT - PADDING
  key_rect = pygame.Rect(x, y, WHITE_KEY_WIDTH, WHITE_KEY_HEIGHT)
  white_keys.append(key_rect)

for i in range(NUM_WHITE_KEYS - 1):
  pattern_index = i % len(BLACK_KEY_PATTERN)
  if BLACK_KEY_PATTERN[pattern_index]:
    white_key = white_keys[i]
    x = white_key.x + WHITE_KEY_WIDTH * 0.75
    y = HEIGHT - WHITE_KEY_HEIGHT - PADDING
    w = int(WHITE_KEY_WIDTH * 0.5)
    h = int(WHITE_KEY_HEIGHT * 0.6)
    key_rect = pygame.Rect(int(x), y, w, h)
    black_keys.append(key_rect)

NOTE_SPEED = 200 # Pixels per second

start_ticks = pygame.time.get_ticks()

notes = load_midi_notes("soft-rain-on-tatami.mid")

PADDING_BEFORE = 10
PADDING_AFTER = 10
max_note_time = max(note["start_time"] + note["duration"] for note in notes)
total_duration = PADDING_BEFORE + max_note_time + PADDING_AFTER

MIDI_LOW = 36
MIDI_HIGH = 96

WHITE_NOTES = [n for n in range(MIDI_LOW, MIDI_HIGH + 1) if (n % 12) not in [1, 3, 6, 8, 10]]
BLACK_NOTES = [n for n in range(MIDI_LOW, MIDI_HIGH + 1) if n not in WHITE_NOTES]

def get_note_position(note_number):
  if note_number in WHITE_NOTES:
    index = WHITE_NOTES.index(note_number)
    key = white_keys[index]
    return key.x, key.width
  elif note_number in BLACK_NOTES:
    index = BLACK_NOTES.index(note_number)
    key = black_keys[index]
    return key.x, key.width
  return None, None

active_keys = set()

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Mimira's Piano")

background = pygame.image.load("background.png").convert()
background = pygame.transform.scale(background, (WIDTH, HEIGHT))

clock = pygame.time.Clock()

frame_count = 0
if not args.preview:
  frames_dir = "frames"
  os.makedirs(frames_dir, exist_ok=True)

running = True
while running:
  for event in pygame.event.get():
    if event.type == pygame.QUIT:
      running = False
  
  screen.blit(background, (0, 0))

  elapsed_time = (pygame.time.get_ticks() - start_ticks) / 1000
  song_time = elapsed_time - PADDING_BEFORE

  # Clear active keys before processing new frame
  active_keys.clear()

  for note in notes:
    time_since_note = song_time - note["start_time"]
    if time_since_note >= 0:
      y = -note["duration"] * NOTE_SPEED + time_since_note * NOTE_SPEED
      height = note["duration"] * NOTE_SPEED
      x, width = get_note_position(note["note_number"])

      if x is not None:
        key_index = None
        if note["note_number"] in WHITE_NOTES:
          key_index = WHITE_NOTES.index(note["note_number"])
        elif note["note_number"] in BLACK_NOTES:
          key_index = BLACK_NOTES.index(note["note_number"])

        if key_index is not None:
          key_y = HEIGHT - WHITE_KEY_HEIGHT - PADDING
          note_bottom = y + height
          note_top = y

          if note_top <= key_y <= note_bottom:
            active_keys.add((note["note_number"], key_index))

        key_y = HEIGHT - WHITE_KEY_HEIGHT - PADDING
        if y + height > key_y:
          overflow = y + height - key_y
          height -= overflow
        if height > 0:
          rect = pygame.Rect(x, int(y), width, int(height))
          pygame.draw.rect(screen, "#cd6018", rect, border_radius=4)

  for i, key in enumerate(white_keys):
    note_number = WHITE_NOTES[i] if i < len(WHITE_NOTES) else None
    is_active = (note_number, i) in active_keys
    color = "#e0d8c8" if is_active else "#faf0e0"
    pygame.draw.rect(screen, color, key, border_radius=4)
    pygame.draw.rect(screen, "#333333", key, 1, border_radius=4)

  for i, key in enumerate(black_keys):
    note_number = BLACK_NOTES[i] if i < len(BLACK_NOTES) else None
    is_active = (note_number, i) in active_keys
    color = "#111111" if is_active else "#333333"
    pygame.draw.rect(screen, color, key, border_radius=4)
    pygame.draw.rect(screen, "#333333", key, 1, border_radius=4)
  
  pygame.display.update()

  if not args.preview:
    frame_filename = os.path.join(frames_dir, f"frame_{frame_count:06d}.png")
    pygame.image.save(screen, frame_filename)
    frame_count += 1

  if not args.preview and elapsed_time > total_duration:
    running = False

  clock.tick(FPS)

pygame.quit()

if not args.preview:
  # Build video with ffmpeg
  output_file = "output.mp4"
  ffmpeg_cmd = [
    "ffmpeg",
    "-y",
    "-framerate", str(FPS),
    "-i", os.path.join(frames_dir, "frame_%06d.png"),
    "-c:v", "libx264",
    "-pix_fmt", "yuv420p",
    output_file
  ]
  print("Generating video with ffmpeg...")
  subprocess.run(ffmpeg_cmd, check=True)
  print(f"Video saved to {output_file}")
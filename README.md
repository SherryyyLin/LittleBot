# LittleBot V6.1

A small 3D-printed desk robot that teaches AI literacy. You teach it gestures with a joystick, then watch it find the nearest match (a simplified cousin of KNN, k-nearest neighbors).

![Little Robot Lab](images/little_robot_lab.png)

[Watch the video](https://youtu.be/G7hqo4oq9Z0)

## Open the web page: click here

**No robot needed.** The Simulator runs on your computer.

| Your computer | What to do |
|---|---|
| **Mac** | Double-click **`website/start_website.command`** (if macOS blocks it, right-click it and choose Open) |
| **Windows** | Run `py website\serve.py --open` in this folder |
| **Any** | Run `python3 website/serve.py --open` in this folder |

**Do not double-click `index.html`.** The page needs the Python server.

1. Install Python 3.9 or later (https://www.python.org/downloads/) and Google Chrome.
2. Download [LittleBot_V6.1_Code.zip](https://github.com/SherryyyLin/LittleBot/raw/main/LittleBot_V6.1_Code.zip) (or this whole repository) and unzip it.
3. In Terminal, go into the folder: `cd path/to/LittleBot_V6.1`
4. Start it with one of the commands above. The page opens, usually at http://127.0.0.1:8765
5. Pick **EN**, then use the Simulator. Keep the Terminal window open. Press Ctrl+C to stop.

## What the robot does

- **Learns your gestures.** Three actions: Dance, Think, Nap. You decide which gesture means which.
- **Guesses.** Three similar examples turn recognition on for an action. It keeps the latest 12 examples per action and uses up to 8 matching ones.
- **Shows faces, moves and plays sounds.** A screen face, a head that turns and nods, a small speaker.
- **Reacts to your hand** with two infrared sensors.

### How it guesses

1. A gesture is recorded as a path on a 16 x 16 grid.
2. The largest group of similar examples is blended into one learned path per action.
3. A new gesture is compared with each learned path (dynamic time warping). The nearest one wins if its similarity score is above 60. Otherwise the robot does not know.

The score shows how alike two paths are. It is not the chance that the robot is right.

## Where is the code?

| What you want | Folder or file |
|---|---|
| **Web page** | `website/index.html`, `website/scripts/`, `website/styles/`, `website/assets/` |
| **Web server and Simulator** | `website/serve.py` |
| **Faces (expression code)** | `CIRCUITPY/robot/display/expressions/` (one file per face) |
| **Face drawing and animation** | `CIRCUITPY/robot/display/` and `display/transitions/` (blink, morph, wipe) |
| **Poses and head movement** | `CIRCUITPY/robot/motion/` (angles, speed and limits in `motion/config.py`) |
| **Action timelines** (which face, sound and move, and when) | `CIRCUITPY/robot/behavior/__init__.py` |
| **Gesture input (joystick)** | `CIRCUITPY/robot/joystick/` |
| **Learning and guessing** | `CIRCUITPY/robot/learning/` and `CIRCUITPY/robot/memory/` |
| **Infrared sensors** | `CIRCUITPY/robot/infrared/` |
| **Sounds** | `CIRCUITPY/robot/speaker/`; `tools/make_music.py` rebuilds the dance music and snore |
| **Bluetooth and USB** | `CIRCUITPY/robot/communication/` |
| **Board entry points** | `CIRCUITPY/boot.py`, `CIRCUITPY/code.py` |
| **3D models** | `models/` (four print plates, plus `03b`, a body with M2 screw mounts) |
| **Wiring** | `wiring/` (PDF guide and two pictures) |
| **Notes in Chinese** | `docs/zh/` |

Keep `website/` and `CIRCUITPY/` side by side. The Simulator runs the same learning code as the robot.

## Parts

- YD-ESP32-S3 N16R8 board with CircuitPython 10.x
- MG90S servo (turn) and MG92B servo (nod)
- 2.2 inch ILI9341 SPI screen, 240 x 320
- KY-023 joystick and two infrared proximity sensors
- MAX98357A amplifier and a small passive speaker
- Regulated external 5 V supply, about 50 cm Dupont wires
- 6 x M2x8 screws, 2 x M2x10 screws, 8 M2 nuts, 2 M2 washers

## Wiring

![Wiring diagram](wiring/04_Wiring_Diagram.png)

Unplug USB and switch off the 5 V supply before touching wires. The servos, amplifier and screen VCC use the external 5 V (check your screen accepts it). All grounds connect together. Full details: [wiring guide PDF](wiring/LittleBot_Wiring_Guide.pdf). The microphone on the diagrams is optional and V6.1 does not use it.

## Put the code on the robot

1. Center both servos before assembly.
2. For the first test set `ENABLE_MOTION = False` in `CIRCUITPY/robot/config.py`.
3. Copy `robot/`, `lib/`, `boot.py`, then `code.py` from **inside** `CIRCUITPY/` to the board's drive.
4. Eject, keep your hands off the joystick and sensors, and press RESET.
5. When everything checks out, set `ENABLE_MOTION = True`.

In normal mode the drive is hidden. To edit files again, cover both infrared sensors, tap RESET and keep them covered for about two seconds.

## License

The code and files made for this project are under the [MIT License](LICENSE). The Adafruit BLE library in `CIRCUITPY/lib/` has its own [MIT license](Adafruit_BLE_LICENSE.txt).

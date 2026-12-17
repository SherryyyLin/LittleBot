# LittleBot V6.1: Little Robot Lab

A web page for a small desk robot that teaches AI literacy. No robot needed: the Simulator runs in your browser.

## Start the website with Python

1. Install Python 3.9 or later from https://www.python.org/downloads/ and Google Chrome.
2. Download [LittleBot_V6.1_Code.zip](https://github.com/SherryyyLin/LittleBot/raw/main/LittleBot_V6.1_Code.zip) and unzip it.
3. Open Terminal (Mac) or Command Prompt (Windows) and go into the unzipped folder:

       cd path/to/LittleBot_V6.1

4. Start the server:

       python3 website/serve.py --open

   On Windows use `py website\serve.py --open`.
5. Your browser opens the page (usually http://127.0.0.1:8765). Pick EN for English, then choose Simulator.
6. Keep the Terminal window open while you play. Press Ctrl+C to stop.

No extra Python packages are needed.

## What is inside

- `website/`: the web page and its local server
- `CIRCUITPY/`: the robot code (the Simulator uses it too, so keep both folders together)

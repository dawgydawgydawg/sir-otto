# Test bench

A local web page for testing a controller together, step by step, instead of describing it in chat.

* **The controller, drawn from above** (now: the Rane ONE), with every knob, fader and button in its place. Controls
  move live as you touch them (read with `aseqdump`), and the ones the current question is about are outlined.
* **Where the sound goes**, live: what Mixxx does with the headphone CUE buttons (read from the mapping's lines in
  Mixxx's log).
* **The questions**, with answer buttons and a note box. Answers are saved at once in the data folder.
* **Every message** the controller sends, named after the control (messages not in the map are shown in red).

Run it on the computer the controller is plugged into (Python 3, no extra packages; needs `aseqdump`/`aconnect`):

    python3 server.py --data DATA_FOLDER --log ~/.mixxx/mixxx.log

then open http://localhost:8765. Put the test in `DATA_FOLDER/questions.json`:

```json
{"title": "Test 1", "intro": "What to set up first.",
 "steps": [{"id": "spk", "text": "Do the speakers play deck 1?", "highlight": ["fader1", "main"],
            "options": ["Yes", "No"]}]}
```

`highlight` uses the control names in `index.html` (`fader1`, `pfl1`, `xfader`, `cuemix`, `d1play`, `fx0`…).
Answers go to `DATA_FOLDER/answers.json`, everything seen to `DATA_FOLDER/events.jsonl`. It listens on
127.0.0.1 only (`--bind` to change).

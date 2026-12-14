# MetaLab (MiniLab)

Realtime browser labs for the Unreal game Prophecy: the game's NN locomotion in plain JavaScript, with slope IK,
wall run and slide, the game's sword, a Jolt sim mode driven like the game's physical character, and skinned UEFN
mannequin / Boss display.

- **Rules for every agent:** [GENERAL_WORKFLOW.md](GENERAL_WORKFLOW.md)
- **The base (run it, controls, code layout, limits):** [journal/MAIN.md](journal/MAIN.md)
- **Each experiment:** branch `lab/<name>`, journal `journal/<name>.md` on that branch.

Quick start: `python3 server.py` then open `http://127.0.0.1:8896/`. The user looks at each branch's lab as an
artifact page, republished after every commit (see the workflow).

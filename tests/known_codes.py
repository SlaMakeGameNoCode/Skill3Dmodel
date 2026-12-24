"""Blender runs this before a tool of the skill, so that the smoke test can answer like someone who opened the pictures."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.environ["SKILL"], "scripts"))
import steps

fresh, seal, made = steps.fresh_code, steps.seal, set()


def remembered():
    code = fresh()
    made.add(code)
    return code


def written_down(picture, code):
    if code in made:
        with open(os.environ["CODES"], "a", encoding="utf-8") as fp:
            fp.write(json.dumps([picture, code]) + "\n")
    return seal(picture, code)


steps.fresh_code, steps.seal = remembered, written_down

"""Settings for this Mac. Change config.json (the file next to this one), not the scripts.

capcut_projects   the folder where CapCut keeps its projects (one folder per project)
whisper_python    the Python that has mlx-whisper and numpy installed (a path that does not start with / or ~ is
                  read from the skills home folder, ~/.capcut-skills)
timecode_region   where CapCut shows "position | total" under the player, as x,y,w,h in screen points; it is
                  different on every screen and window layout: capcut_screen.py prints yours

The Python environment, the helper tools, the backups and the learned positions live in one fixed folder,
~/.capcut-skills (or $CAPCUT_SKILLS_HOME), so a plugin update or reinstall never deletes them. Settings you change go
in ~/.capcut-skills/config.json (only the keys you change); config.json next to this file holds the defaults.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
HOME_DIR = os.path.expanduser(os.environ.get("CAPCUT_SKILLS_HOME", "~/.capcut-skills"))
BIN = os.path.join(HOME_DIR, "bin")
USER_CONFIG = os.path.join(HOME_DIR, "config.json")
_c = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
if os.path.exists(USER_CONFIG):
    _c.update(json.load(open(USER_CONFIG, encoding="utf-8")))


def _path(v):
    v = os.path.expanduser(v)
    return v if os.path.isabs(v) else os.path.join(HOME_DIR, v)


def tool(name):
    """One of the five Swift helpers (click, curtain, ocr, ocrfind, ocrboxes), built into ~/.capcut-skills/bin."""
    return os.path.join(BIN, name)


CAPCUT_PROJECTS = _path(_c["capcut_projects"])
WHISPER_PYTHON = _path(_c["whisper_python"])
TIMECODE_REGION = _c["timecode_region"]
DATA = os.path.join(HOME_DIR, "data")          # reel-cache (analysis per clip) and capcut-backups (a copy before every write)

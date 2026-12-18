"""Settings for this Mac. Change config.json (the file next to this one), not the scripts.

capcut_projects   the folder where CapCut keeps its projects (one folder per project)
whisper_python    the Python that has mlx-whisper and numpy installed (a path that does not start with / or ~ is
                  read from this folder)
timecode_region   where CapCut shows "position | total" under the player, as x,y,w,h in screen points; it is
                  different on every screen and window layout: capcut_screen.py prints yours
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
_c = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))


def _path(v):
    v = os.path.expanduser(v)
    return v if os.path.isabs(v) else os.path.join(HERE, v)


CAPCUT_PROJECTS = _path(_c["capcut_projects"])
WHISPER_PYTHON = _path(_c["whisper_python"])
TIMECODE_REGION = _c["timecode_region"]
DATA = os.path.join(HERE, "data")          # reel-cache (analysis per clip) and capcut-backups (a copy before every write)

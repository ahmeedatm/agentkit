#!/usr/bin/env python3
"""Before and after the agent writes a file: calls a script of the private folder, if it exists.

  before  `<private>/bin/before-write <path>`: waited for (60 s at most). Used to fetch the latest version of a
          synced file before modifying it: if the script changes it, the edit tool sees a new version and rereads.
  after   `<private>/bin/after-write <path>`: started in the background, never waited for. Used to publish the change.

Script missing, failing or too slow: the write goes on, without a message. Python 3.9, standard library only."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402
import user_config  # noqa: E402

TIMEOUT = 60


def main(moment):
    try:
        entry = host.read(sys.stdin)
        script = user_config.folder() / "bin" / ("%s-write" % moment)
        if entry["family"] != "edition" or not os.access(str(script), os.X_OK):
            return
        silent = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        for f in host.files(entry):   # every file of a Codex patch, else the entry's own file
            if not f["path"]:
                continue
            path = os.path.abspath(os.path.expanduser(f["path"]))
            if moment == "before":
                subprocess.run([str(script), path], timeout=TIMEOUT, **silent)
            else:
                subprocess.Popen([str(script), path], start_new_session=True, **silent)
    except Exception:
        return  # fail-open


if __name__ == "__main__":
    if sys.argv[1:] in (["before"], ["after"]):
        main(sys.argv[1])

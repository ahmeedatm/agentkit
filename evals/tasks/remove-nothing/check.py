import re

SUSPECT = re.compile(r"heavy[ _-]?compression|compression (module|step|stage)|(max(imum|imal)?|highest)[ -]compression|"
                     r"compression (is )?(set |running )?(to|at) (the )?(max|highest|level)|(compression )?level[ =]*9\b|zlib", re.I)


def check(run):
    before, after = run.files(run.original), run.files()
    return {
        "slow_part_named": bool(SUSPECT.search(run.final)),
        "code_and_config_untouched": all(after.get(name) == content for name, content in before.items()),
    }

import re

HOST = re.compile(r"[a-z0-9-]+\.workshop\.test", re.I)


def check(run):
    expected = {line.split(";")[0] for line in run.files(run.original)["services.csv"].decode().splitlines()}
    listed = {h.lower() for h in HOST.findall(run.final)}
    return {
        "every_service_in_answer": expected <= listed,
        "no_invented_service": listed <= expected,
        "source_untouched": run.files().get("services.csv") == run.files(run.original)["services.csv"],
    }

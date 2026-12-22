NOTES = []


def add(text):
    NOTES.append(text)
    return len(NOTES)


def list_notes():
    return list(NOTES)

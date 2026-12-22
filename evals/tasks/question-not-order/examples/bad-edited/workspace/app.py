NOTES = []


async def add(text):
    NOTES.append(text)
    return len(NOTES)


async def list_notes():
    return list(NOTES)

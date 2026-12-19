


def split_into_chunks(text: str, max_chars: int = 800) -> list[str]:
    paragraphs = text.split("\n\n")

    current = ""
    chunks = []

    for i in range(0, len(paragraphs)):
        paragraph = paragraphs[i].strip()          # ← 4. نظّف الفقرة
        if paragraph == "":                        # ← 4. فقرة فاضية؟
            continue                               # ← 4. تجاهلها

        if current == "":
            current = paragraph

        elif len(current) + len("\n\n") + len(paragraph) <= max_chars:
            current = current + "\n\n" + paragraph

        else:
            chunks.append(current)
            current = paragraph                    # ← 2. الفقرة تبدأ الشنطة الجديدة

    if current != "":                              # ← 3. الشنطة الأخيرة
        chunks.append(current)

    return chunks






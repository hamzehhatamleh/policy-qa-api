import os

CHUNK_MAX_CHARS = int(os.getenv("CHUNK_MAX_CHARS", "800"))





def split_into_chunks(text: str, max_chars: int = CHUNK_MAX_CHARS) -> list[str]:
    # Step 1: text → clean paragraphs
    cleaned_paragraphs = []
    for paragraph in text.split("\n\n"):
        cleaned = paragraph.strip()
        if cleaned:
            cleaned_paragraphs.append(cleaned)

    # Step 2: join small paragraphs into chunks
    chunks = []
    current = ""

    for paragraph in cleaned_paragraphs:
        if not current:                                        
            current = paragraph
        elif len(current) + 2 + len(paragraph) <= max_chars:  
            current = current + "\n\n" + paragraph
        else:                                                 
            chunks.append(current)                           
            current = paragraph                                

    if current:                                                
        chunks.append(current)

    return chunks
if __name__ == "__main__":
    sample = "Para one is short.\n\nPara two is also short.\n\nPara three."
    print(split_into_chunks(sample, max_chars=40))

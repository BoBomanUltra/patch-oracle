from pathlib import Path


def load_chunks():

    chunks = []
    versions = []

    for file in sorted(Path("Planning").glob("*.txt")):
        name = file.stem
        name = name[5:]
        with open(file) as f:
            file_text = f.read()
            temp = file_text.split("\n\n")
            chunks += temp
            versions += [name] * len(temp)

    return chunks, versions



def main():
    chunks, versions = load_chunks()

    print(len(chunks), "chunks")
    for i in range(len(chunks)):
        print("---")
        print(versions[i])
        print(chunks[i])

# __name__ is a python hidden variable that gets set based on what file is getting ran
# If file is ran, it is '__main__', if it is imported, it is 'fileName.py'
if __name__ == "__main__":
    main()
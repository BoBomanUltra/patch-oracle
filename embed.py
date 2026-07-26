import chromadb
from loader import load_chunks 

def build_collection():
    chunks, versions = load_chunks()

    client = chromadb.PersistentClient(path = "chroma_db")

    collection = client.get_or_create_collection(name = 'patches')
    

    metadata_list = []
    ids = []
    curr_patch = ""
    position = 0
    for i in range(len(chunks)):
        if (versions[i] != curr_patch):
            position = 0
            curr_patch = versions[i]
        s = versions[i] + "-" + str(position)
        ids.append(s)
        metadata_list.append({"patch" : versions[i]})
        position += 1

    collection.upsert(documents = chunks, ids = ids, metadatas = metadata_list)

    return collection

def main():
    collection = build_collection()

    print(collection.count(), "chunks stored")

if __name__ == "__main__":
    main()







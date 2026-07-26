import chromadb

def search_patches(question):
    client = chromadb.PersistentClient(path = "chroma_db")
    collection = client.get_collection(name = 'patches')

    results = collection.query(query_texts = [question], n_results = 3)

    return results

def main():
    s = "What changed with Yoru?"

    results = search_patches(s)

    print("We have", len(results['documents'][0]), "results")

    for i in range(len(results['documents'][0])):
        print(results['ids'][0][i], results['documents'][0][i], results['distances'][0][i])


if __name__ == "__main__":
    main()
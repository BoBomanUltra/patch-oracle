import anthropic
from search import search_patches
from dotenv import load_dotenv
import json
from datetime import datetime

load_dotenv() #Just loads our environmental variables in this file

def answer_question(question):
    client = anthropic.Anthropic()
    results = search_patches(question)

    docs = results['documents'][0]
    dicts = results['metadatas'][0]

    for i in range(len(docs)):
        docs[i] = f"[Patch {dicts[i]['patch']}] {docs[i]}"

    context = "\n\n".join(docs)

    prompt = f"""
Here are the relevant patch notes: 
{context}

Question: {question}

Answer only from the notes above, Say I don't know otherwise

Cite the Patch number for every change

if notes conflict, prefer the newer patch

if a change appears in multiple patches, show the sequence newest to oldest
"""

    message = client.messages.create(
        model="claude-sonnet-5",
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}]
    )



    for i in range(len(message.content)):
        if (message.content[i].type == 'text'):
            log_requests(question, docs, results['distances'][0], message.content[i].text)
            return message.content[i].text
    # return message.content[0].text

def log_requests(question, docs, distances, answer):
    log = {
        "time" : datetime.now().isoformat(),
        "questions" : question,
        "docs" : docs,
        "distances" : distances,
        "answer" : answer
    }
    
    with open("log.jsonl", "a") as f:
        f.write(json.dumps(log) + "\n")
  
def main():
    question = "What changed with Miks?"

    answer = answer_question(question)

    print("Question:", question)
    print()
    print("Answer:", answer)


if __name__ == "__main__":
    main()
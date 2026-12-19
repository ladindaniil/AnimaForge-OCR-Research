from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8080/v1",
    api_key="EMPTY"
)

messages = [
    {"role": "system", "content": None}
]

def llm_batch_correction(preds):
    



    messages[0]['content']=f"""Your task is to correct errors in text produced by an OCR system.
lines = {preds}
Here is processing instructions
1. process line.
2. remember it.
3. Forget previous line context.
4. Repeat.
Finally: Stack corrected lines into len(lines)-length list. Print without extra. 

"""

    response = client.chat.completions.create(
        model="Qwen/Qwen3-8B",
        messages=messages,
        temperature=0.3
    )

    answer = response.choices[0].message.content

    # print("Qwen:", answer.split('\n'))
    
    return answer

def run(content:list[str]):
    a=llm_batch_correction(content)
    print(a)


# p=[('theposterior-probabiliywithin.a.set-time-window.', 0.47286099195480347), ('viblbf.hy-tepre-igpevon.eveuesunwnexewminoer', 0.18296855688095093)]
# llm_batch_correction(p)
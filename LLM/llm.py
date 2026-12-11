from openai import OpenAI
SYSTEM_PROMPT = """You are an OCR post-processing engine. Your task is to correct errors in text produced by an OCR system.
I input OCR text lines delimiter = '\n', you output corrected sentences delimiter = '\n'.

"""

client = OpenAI(
    base_url="http://192.168.1.108:8080/v1",
    api_key="EMPTY"
)

messages = [
    {"role": "system", "content": SYSTEM_PROMPT},{}
]


def llm_batch_correction(preds):
    



    messages[1]={
        "role": "user",
        "content": "\n".join(x[0]for x in preds)
    }

    response = client.chat.completions.create(
        model="Qwen/Qwen3-8B",
        messages=messages,
        temperature=0.3
    )

    answer = response.choices[0].message.content

    # print("Qwen:", answer.split('\n'))
    print("Qwen:", answer)
    return answer.split("\n")

# p=[('theposterior-probabiliywithin.a.set-time-window.', 0.47286099195480347), ('viblbf.hy-tepre-igpevon.eveuesunwnexewminoer', 0.18296855688095093)]
# llm_batch_correction(p)
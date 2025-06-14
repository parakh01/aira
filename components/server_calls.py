from openai import OpenAI

client = OpenAI()

# ----- Shared function to call GPT-4o -----
def call_model_with_prompt(model_name, prompt: str) -> str:
    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.2
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error calling GPT-4o: {e}")
        return "REJECT: model error"
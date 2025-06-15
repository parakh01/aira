from openai import OpenAI
import os
from collections import deque
import json
from utils import dict_list_to_space_separated_str, convert_json_to_dict

client = OpenAI()

# def call_moderation_client(model_name, prompt: str) -> str:
#     print(prompt)
#     response = client.moderations.create(
#         model=model_name,
#         input=prompt,
#     )   
#     print(response)
#     return response

# ----- Shared function to call GPT-4o -----
def call_model_with_prompt(model_name, prompt: str, user) -> str:
    # return '{\n  "can_answer": "true",\n  "answer": "accept",\n  "confidence_score": 1\n}'
    try:
        response = client.chat.completions.create(
            model=model_name,
            user=user,
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.2
        )
        print(response.choices[0].message.content.strip())
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error calling GPT-4o: {e}")
        return '{\n  "can_answer": "false",\n  "answer": "reject",\n  "confidence_score": 1\n}'
 


class LLMCall():
    # need to modify this to use the OpenAI client for faster response times #TODO
    def __init__(self, model_name="gpt-4o-mini", system_message='', temperature=0.2, memory=True, user=None):
        self.model_name = model_name
        self.temperature = temperature
        self.memory = memory
        self.user = user
        if system_message == '':
            print("No system message provided, quitting")
            quit()
        self.system_message = {"role": "system", "content": system_message}

        if self.memory:
            self.mem_messages = deque()
            self.mem_messages.append(self.system_message)
        else:
            self.mem_messages = None

    def call(self, user_message: str) -> str:
        """
        Calls the LLM with the provided user message and returns the response.
        
        :param user_message: The message from the user.
        :param user: The user object containing user information.
        :return: The response from the LLM.
        can be used for initial call as well as subsequent calls with memory.
        """
        if self.mem_messages is not None:
            self.mem_messages.append({"role": "user", "content": user_message})
            response = call_model_with_prompt(self.model_name, dict_list_to_space_separated_str(list(self.mem_messages)), \
                                              self.user.device_name)
            self.mem_messages.append({"role": "assistant", "content": response})
        else:
            prompt = self.system_message + [{"role": "user", "content": user_message}]
            response = call_model_with_prompt(self.model_name, dict_list_to_space_separated_str(prompt), self.user.device_name)
        
        return response
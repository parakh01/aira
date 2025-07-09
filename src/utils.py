
import json
from collections import deque

def replace_str_with_underscore(input_string):
    """
    Replaces spaces in the input string with underscores.
    
    :param input_string: The string to process.
    :return: The modified string with spaces replaced by underscores.
    """
    return input_string.replace(" ", "_")

def dict_list_to_space_separated_str(dict_list):
    return ' '.join(json.dumps(d) for d in dict_list)  

def convert_json_to_dict(response):
    cleaned_json = response.replace("```json", "").strip()
    if cleaned_json.endswith('```'):
        cleaned_json = cleaned_json[:-4]

    # Ensure it's valid JSON
    try:
        response_json = json.loads(cleaned_json)
    except json.JSONDecodeError:
        print("Error: Response is not valid JSON.")

    return response_json


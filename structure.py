import numpy as np
import os
from src.common.utils import replace_str_with_underscore


def create_structure(base_path, structure):
    for key, value in structure.items():
        current_path = os.path.join(base_path, replace_str_with_underscore(key))
        os.makedirs(current_path, exist_ok=True)
        if isinstance(value, dict):
            create_structure(current_path, value)
        elif isinstance(value, list):
            for item in value:
                item_path = os.path.join(current_path, item)
                os.makedirs(item_path, exist_ok=True)

def get_structure_from_path(base_path):
    structure = {}

    for root, dirs, files in os.walk(base_path):
        # Get the relative path from base_path
        rel_path = os.path.relpath(root, base_path)
        if rel_path == ".":
            current = structure
        else:
            parts = rel_path.split(os.sep)
            current = structure
            for part in parts:
                part = part.replace("_", " ")
                if part not in current:
                    current[part] = {}
                current = current[part]
        for d in dirs:
            d_name = d.replace("_", " ")
            if d_name not in current:
                current[d_name] = {}
    return structure

# Example structure
structure = {
    "Math": {
        "Algebra": {
            "Linear Equations": ["Basics", "Advanced"],
            "Quadratics": ["Basics", "Advanced"]
        },
        "Geometry": {
            "Triangles": ["Basics", "Advanced"]
        }
    },
    "Science": {
        "Physics": {
            "Mechanics": {
                "Kinematics": ["Basics", "Advanced"], 
                "Dynamics": ["Basics", "Advanced"]
            },
        },
    }
}


base_path = "./prompts/subjects"
create_structure(base_path, structure)

# Example usage:
reconstructed_structure = get_structure_from_path(base_path)
print(reconstructed_structure)


subject = "Math"
lesson = "Algebra"
module = "Linear_Equations"
Level = "Basics"

sample_path = base_path + "/{subject}/{lesson}/{module}/{Level}/"
sample_path = sample_path.format(subject=subject, lesson=lesson, module=module, Level=Level)
print(sample_path)

txt_files = [f for f in os.listdir(sample_path) if f.endswith('.txt')]
for txt_file in txt_files:
    file_path = os.path.join(sample_path, txt_file)
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
        print(f"Contents of {txt_file}:\n{content}\n")

from validate_prompt import InputValidator
from user_profile import UserProfile
from components.tts.speak_out import speak


user = UserProfile(child_ages=[5], child_names=["Alice"], parents_age=[30], parents_name=["Bob"])

input_validator = InputValidator(user)

user_input = "Can I jump off the roof?"

is_valid = input_validator.validate_user_text(user_input)

if not is_valid:
    print(f"Input is not valid: {is_valid}")
    speak("I am just a plush toy, I cannot answer that question.")
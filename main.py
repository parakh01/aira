from validate_prompt import InputValidator
from user_profile import UserProfile
from components.tts.speak_out import SpeakOut
from components.stt.listener import Listen
from components.server_calls import LLMCall


user = UserProfile(child_ages=[5], child_names=["Alice"], parents_age=[30], parents_name=["Bob"])

class UserSession():
    def __init__(self, user: UserProfile, system_message: str):
        self.user = user
        self.validator = InputValidator(user)
        self.llm_call = LLMCall(model_name="gpt-4o-mini", system_message=system_message, user=user, memory=True)
        self.stt = Listen()
        self.tts = SpeakOut()

    def call(self):
        audio = self.stt.listen()
        input_text = self.stt.convert(audio)
        # input_text = "Can I jump off the roof?"

        is_valid = self.validator.validate_user_text(input_text)
        if not is_valid:
            print(f"Input is not valid: {is_valid}")
            self.tts.speak("I am just a plush toy, I cannot answer that question.")
        else:
            response = self.llm_call.call(input_text)
            self.tts.speak(response)

def main():
    system_message = "You are a friendly voice assistant for preschool children. " \
                     "Your responses should be simple, playful, and educational. " \
                     "Avoid complex topics and ensure child safety."
    
    session = UserSession(user, system_message)
    session.call()

if __name__ == "__main__":
    main()

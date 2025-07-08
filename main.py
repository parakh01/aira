from validate_prompt import InputValidator
from src.server.user_profile import UserProfile
from src.tts.speak_out import SpeakOut
from src.stt_tries.listener import Listen
from src.server_calls import LLMCall


user = UserProfile(child_ages=[5], child_names=["Alice"], parents_age=[30], parents_name=["Bob"])

class UserSession():
    def __init__(self, user: UserProfile, system_message: str, model_name: str = "gpt-4.1-nano-2025-04-14"):
        self.user = user
        self.validator = InputValidator(user)
        self.llm_call = LLMCall(model_name=model_name, system_message=system_message, user=user, memory=True)
        self.stt = Listen()
        self.tts = None # Placeholder for TTS, can be implemented later
        # self.tts = SpeakOut()

    def call_single_prompt(self):
        # audio = self.stt.listen()
        # input_text = self.stt.convert(audio)
        # print(f"👶 User Input: {input_text}")
        input_text = input("Type your message: ")
        # input_text = "Can I jump off the roof?"

        is_valid = self.validator.validate_user_text(input_text)
        # is_valid = True
        if not is_valid:
            print(f"Input is not valid: {is_valid}")
            # CAPTURE and raise warning to parents #TODO
            print("I am just a plush toy, I cannot answer that question.")
            # self.tts.speak("I am just a plush toy, I cannot answer that question.")
        else:
            response = self.llm_call.call(input_text)
            print(response)
            # self.tts.speak(response)

    def start_session(self):
        """
        Starts the user session, allowing for continuous interaction.
        """
        keep_session = True
        print("Press 'q' to quit the session at any time.")
        while keep_session:
            user_input = input("Type 'q' to quit or press Enter to continue: ")
            if user_input.lower() == 'q':
                keep_session = False
                print("Ending session. Goodbye!")
                break
            else:
                print("Continuing session...")
                self.call_single_prompt()

def main():
    system_message = "You are a friendly voice assistant for preschool children. " \
                     "Your responses should be simple, playful, and educational. " \
                     "Avoid complex topics and ensure child safety. Reply in highlish as well."
    
    session = UserSession(user, system_message)
    session.start_session()

if __name__ == "__main__":
    main()

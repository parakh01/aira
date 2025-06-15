import sounddevice as sd
import numpy as np
from scipy.io.wavfile import write


class Listen:
    """
    Class to handle text-to-speech (TTS) functionality.
    This class is a placeholder and should be implemented with actual TTS logic.
    """

    def __init__(self):
        self.sample_rate = 16000  # Default sample rate for audio recording
        self.channels = 1  # Mono audio
        self.duration = 5
        pass

    def convert(self, audio_data):
        """
        Method to handle text-to-speech (TTS) functionality.
        This method is a placeholder and should be implemented with actual TTS logic.
        """
        # Placeholder for TTS implementation
        print("This method will handle speech-to-text functionality.")
        # Example: Use a TTS library to convert text to speech here
        return "Hi how are you?"
    
    def listen(self):
        """
        Method to handle listening functionality.
        """
        return "Hi how are you?"

        print("Listening for {} seconds...".format(self.duration))
        audio_data = sd.rec(int(self.duration * self.sample_rate), samplerate=self.sample_rate, channels=self.channels, dtype='int16')
        sd.wait()
        audio_data = np.squeeze(audio_data)
        print(audio_data)
        return audio_data
    



def main():
    listener = Listen()
    audio = listener.listen()
    fs = 16000  # Sample rate
    write("./output.wav", fs, audio)
    print("Audio saved to output.wav")
    # input_text = listener.convert(audio)
    # print(f"👶 User Input: {input_text}")

if __name__ == "__main__":
    main()
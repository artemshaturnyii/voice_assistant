import requests
import pyttsx3
import json
import os
import io
import threading
import time
from PIL import Image
import sounddevice as sd
import numpy as np
import queue
from vosk import Model, KaldiRecognizer

# Initialize TTS engine
engine = pyttsx3.init()
engine.setProperty('rate', 150)

# TTS queue and worker thread
tts_queue = queue.Queue()

def tts_worker():
    """Background thread for TTS processing"""
    while True:
        text = tts_queue.get()
        if text is None:
            break
        try:
            engine.say(text)
            engine.runAndWait()
        except Exception as e:
            print(f"TTS Error: {e}")
        finally:
            tts_queue.task_done()

# Start background TTS thread
tts_thread = threading.Thread(target=tts_worker, daemon=True)
tts_thread.start()

def speak(text):
    print(f"Assistant: {text}")
    tts_queue.put(text)
    time.sleep(0.1)

# Initialize Vosk model and recognizer
model = Model("models")  
recognizer = KaldiRecognizer(model, 16000)

# Global state
current_image_url = None
current_image_data = None
audio_queue = queue.Queue()
is_listening = True

def get_random_dog_image():
    global current_image_url, current_image_data
    try:
        response = requests.get("https://dog.ceo/api/breeds/image/random")
        data = response.json()
        current_image_url = data["message"]
        img_response = requests.get(current_image_url)
        current_image_data = img_response.content
        speak("Got a dog picture!")
        return True
    except Exception as e:
        speak("Could not load the image. Try again later.")
        return False

def show_image():
    if current_image_data:
        try:
            image = Image.open(io.BytesIO(current_image_data))
            image.show(title="Dog Image")
            speak("Image displayed.")
        except Exception as e:
            speak("Could not display the image.")
    else:
        speak("No image loaded yet. Say 'next' to get one.")

def save_image():
    if current_image_data:
        try:
            image = Image.open(io.BytesIO(current_image_data))
            filename = "dog_image.jpg"
            image.save(filename)
            speak(f"Image saved as {filename}.")
        except Exception as e:
            speak("Could not save the image.")
    else:
        speak("No image to save. Load an image first.")

def name_breed():
    if current_image_url:
        try:
            parts = current_image_url.split('/')
            breed = parts[-2] if len(parts) > 2 else "unknown"
            speak(f"The breed is {breed.replace('-', ' ')}.")
        except Exception as e:
            speak("Could not determine the breed.")
    else:
        speak("No image loaded. Say 'next' to load one.")

def get_resolution():
    if current_image_data:
        try:
            image = Image.open(io.BytesIO(current_image_data))
            width, height = image.size
            speak(f"Image resolution is {width} by {height} pixels.")
        except Exception as e:
            speak("Could not retrieve image resolution.")
    else:
        speak("No image loaded. Load an image first.")

def process_command(command):
    match command:
        case cmd if "show" in cmd:
            show_image()
        case cmd if "save" in cmd:
            save_image()
        case cmd if "next" in cmd:
            if get_random_dog_image():
                pass
        case cmd if "breed" in cmd:
            name_breed()
        case cmd if "resolution" in cmd:
            get_resolution()
        case _:
            speak("Unrecognized command. Please try again.")

# Audio callback
def audio_callback(indata, frames, time, status):
    audio_queue.put(indata.copy())

# Listening loop
def listen():
    global is_listening
    with sd.InputStream(samplerate=16000, blocksize=8192, channels=1, dtype='int16', callback=audio_callback):
        print("Listening for commands...")
        while is_listening:
            data = audio_queue.get()
            if recognizer.AcceptWaveform(data.tobytes()):
                result = recognizer.Result()
                result_dict = json.loads(result)
                if 'text' in result_dict:
                    command = result_dict['text'].lower().strip()
                    print(f"You said: {command}")
                    if "exit" in command or "quit" in command:
                        speak("Goodbye!")
                        time.sleep(1)
                        is_listening = False
                        break
                    process_command(command)

# Entry point
if __name__ == "__main__":
    speak("Dog image assistant activated. Say a command.")
    time.sleep(2)
    if get_random_dog_image():
        listen()

import cv2
import customtkinter as ctk
from PIL import Image, ImageTk
from deepface import DeepFace
import threading
import time
import keyboard
import numpy as np
from datetime import datetime
import tkinter as tk
from tkinter import scrolledtext, filedialog
import pyttsx3
import csv
import os


class EmotionAnalyzer:
    def __init__(self):
        self.root = ctk.CTk()
        self.root.title("Emotion-Aware Code Assistant")
        self.root.geometry("1400x900")
        
        # Configure grid
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)
        
        # Initialize variables
        self.typing_start_time = None
        self.total_chars = 0
        self.frustration_score = 0
        self.emotion_history = []
        self.typing_speed_history = []
        
        # Left frame for webcam and emotion
        self.left_frame = ctk.CTkFrame(self.root)
        self.left_frame.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        
        # Webcam display
        self.webcam_label = ctk.CTkLabel(self.left_frame, text="")
        self.webcam_label.pack(pady=10)
        
        # Emotion display
        self.emotion_label = ctk.CTkLabel(self.left_frame, text="Emotion: ", font=("Arial", 20))
        self.emotion_label.pack(pady=10)
        
        # Frustration score display
        self.frustration_label = ctk.CTkLabel(self.left_frame, text="Frustration Score: 0", font=("Arial", 16))
        self.frustration_label.pack(pady=5)
        
        # Typing speed display
        self.typing_speed_label = ctk.CTkLabel(self.left_frame, text="Typing Speed: 0 cps", font=("Arial", 16))
        self.typing_speed_label.pack(pady=5)
        
        # Typing-based emotion display
        self.typing_emotion_label = ctk.CTkLabel(self.left_frame, text="Typing Emotion: ", font=("Arial", 16))
        self.typing_emotion_label.pack(pady=5)

        # Stress level meter
        self.stress_label = ctk.CTkLabel(self.left_frame, text="Stress Level:", font=("Arial", 16))
        self.stress_label.pack(pady=5)
        self.stress_meter = ctk.CTkProgressBar(self.left_frame, width=200)
        self.stress_meter.pack(pady=5)
        self.stress_meter.set(0)
        
        # Right frame for code and suggestions
        self.right_frame = ctk.CTkFrame(self.root)
        self.right_frame.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
        
        # Task description
        self.task_label = ctk.CTkLabel(self.right_frame, text="Task Description:", font=("Arial", 16))
        self.task_label.pack(pady=5)
        
        self.task_text = ctk.CTkTextbox(self.right_frame, width=400, height=50)
        self.task_text.pack(pady=5, padx=10, fill="x")
        self.task_text.insert("1.0", "Write a function to calculate the sum of two numbers")
        
        # Code display
        self.code_label = ctk.CTkLabel(self.right_frame, text="Your Code:", font=("Arial", 16))
        self.code_label.pack(pady=5)
        
        self.code_text = scrolledtext.ScrolledText(self.right_frame, width=60, height=12, font=("Consolas", 12))
        self.code_text.pack(pady=5, padx=10, fill="both", expand=True)
        self.code_text.insert("1.0", self.sample_code)
        self.code_text.config(state=tk.NORMAL)
        
        # Error display
        self.error_text = ctk.CTkTextbox(self.right_frame, width=400, height=100)
        self.error_text.pack(pady=5, padx=10, fill="both")
        
        # Suggestion display
        self.suggestion_text = ctk.CTkTextbox(self.right_frame, width=400, height=100)
        self.suggestion_text.pack(pady=5, padx=10, fill="both")
        
        # Add Save/Export button
        self.save_button = ctk.CTkButton(self.right_frame, text="Save/Export Code & Suggestions", command=self.save_export)
        self.save_button.pack(pady=5)
        
        # Session log file
        self.session_log_file = "session_log.csv"
        if not os.path.exists(self.session_log_file):
            with open(self.session_log_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["timestamp", "emotion", "typing_speed", "frustration_score", "code", "suggestion"])
        
        # Voice engine
        self.voice_engine = pyttsx3.init()
        self.voice_feedback_given = False
        
        # Initialize webcam
        self.cap = cv2.VideoCapture(0)
        self.is_running = True
        
        # Start webcam thread
        self.webcam_thread = threading.Thread(target=self.update_webcam)
        self.webcam_thread.daemon = True
        self.webcam_thread.start()
        
        # Start typing monitoring
        self.start_typing_monitor()
        
        # Sample code with error
        self.sample_code = """def calculate_sum(a, b):
    return a + b

result = calculate_sum(5, '3')  # Error: trying to add int and str
print(result)"""
        
        self.code_text.insert("1.0", self.sample_code)
        self.update_error_and_suggestion()
        
    def start_typing_monitor(self):
        def on_key_press(event):
            if self.typing_start_time is None:
                self.typing_start_time = datetime.now()
            self.total_chars += 1
            self.update_typing_speed()
        
        keyboard.on_press(on_key_press)
    
    def get_typing_emotion(self, speed):
        if speed > 6:
            return ("Excited/Fast 😃", "#00FF00")
        elif speed > 3:
            return ("Focused 🙂", "#66FF66")
        elif speed > 1:
            return ("Calm/Neutral 😐", "#FFFF00")
        elif speed > 0.2:
            return ("Confused/Sad 😢", "#FFA500")
        else:
            return ("Frustrated/Blocked 😡", "#FF0000")

    def update_stress_meter(self):
        # Use latest avg typing speed
        avg_speed = np.mean(self.typing_speed_history) if self.typing_speed_history else 0
        stress = min(1.0, (self.frustration_score / 100 + (6 - min(avg_speed, 6)) / 6) / 2)
        self.stress_meter.set(stress)
        if stress > 0.7:
            self.stress_meter.configure(progress_color="#FF0000")
        elif stress > 0.4:
            self.stress_meter.configure(progress_color="#FFA500")
        else:
            self.stress_meter.configure(progress_color="#00FF00")

    def update_typing_speed(self):
        if self.typing_start_time:
            current_time = datetime.now()
            time_diff = (current_time - self.typing_start_time).total_seconds()
            if time_diff > 0:
                typing_speed = self.total_chars / time_diff
                self.typing_speed_history.append(typing_speed)
                if len(self.typing_speed_history) > 10:
                    self.typing_speed_history.pop(0)
                avg_speed = np.mean(self.typing_speed_history)
                self.typing_speed_label.configure(text=f"Typing Speed: {avg_speed:.2f} cps")
                # Typing-based emotion
                typing_emotion, color = self.get_typing_emotion(avg_speed)
                self.typing_emotion_label.configure(text=f"Typing Emotion: {typing_emotion}")
                self.update_stress_meter()
                self.update_frustration_score()
    
    def calculate_emotion_score(self, emotion):
        emotion_scores = {
            'angry': 80,
            'disgust': 70,
            'fear': 60,
            'sad': 50,
            'neutral': 30,
            'surprise': 40,
            'happy': 20
        }
        return emotion_scores.get(emotion, 30)
    
    def update_frustration_score(self):
        if not self.emotion_history:
            return
        
        # Calculate emotion-based score
        emotion_score = self.calculate_emotion_score(self.emotion_history[-1])
        
        # Calculate typing speed score
        if self.typing_speed_history:
            avg_speed = np.mean(self.typing_speed_history)
            typing_score = max(0, 100 - (avg_speed * 10))  # Lower speed = higher frustration
        else:
            typing_score = 50
        
        # Combine scores with weights
        self.frustration_score = (0.6 * emotion_score + 0.4 * typing_score)
        self.frustration_label.configure(text=f"Frustration Score: {self.frustration_score:.1f}")
        
        self.update_stress_meter()
        
        # Update suggestions based on frustration level
        self.update_error_and_suggestion(self.emotion_history[-1])
    
    def get_emoji(self, emotion):
        emoji_map = {
            'angry': '😡',
            'disgust': '🤢',
            'fear': '😱',
            'sad': '😢',
            'neutral': '😐',
            'surprise': '😲',
            'happy': '😊'
        }
        return emoji_map.get(emotion, '😐')

    def update_webcam(self):
        while self.is_running:
            ret, frame = self.cap.read()
            if ret:
                # Convert frame to RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                try:
                    # Analyze emotion
                    result = DeepFace.analyze(frame_rgb, actions=['emotion'], enforce_detection=False)
                    emotion = result[0]['dominant_emotion']
                    self.emotion_history.append(emotion)
                    if len(self.emotion_history) > 10:
                        self.emotion_history.pop(0)
                    emoji = self.get_emoji(emotion)
                    self.emotion_label.configure(text=f"Emotion: {emotion.capitalize()} {emoji}")
                    self.update_frustration_score()
                except:
                    pass
                # Convert frame to PhotoImage
                img = Image.fromarray(frame_rgb)
                img = ImageTk.PhotoImage(image=img)
                # Update webcam display
                self.webcam_label.configure(image=img)
                self.webcam_label.image = img
            time.sleep(0.1)
    
    def highlight_error(self, line_num):
        self.code_text.tag_remove("error", "1.0", tk.END)
        self.code_text.tag_configure("error", background="#FFCCCC")
        self.code_text.tag_add("error", f"{line_num}.0", f"{line_num}.end")

    def update_error_and_suggestion(self, emotion=None):
        # Clear previous content
        self.error_text.delete("1.0", "end")
        self.suggestion_text.delete("1.0", "end")
        # Display error
        error_msg = "Error: Type mismatch in calculate_sum function\nLine 4: Cannot add integer and string"
        friendly_explanation = "\n\n❗ **Explanation:**\nYou are trying to add a number (5) and a string ('3'). In Python, you can't add numbers and strings directly. You need to convert the string to an integer first using int('3')."
        self.error_text.insert("1.0", error_msg + friendly_explanation)
        # Generate adaptive suggestions based on frustration level
        if self.frustration_score > 70:
            suggestion = "Take a break! The error is simple - you're trying to add a string and a number.\nTry: result = calculate_sum(5, int('3'))"
        elif self.frustration_score > 50:
            suggestion = "Don't worry! This is a common type error.\nFix: Convert '3' to integer using int('3')"
        elif self.frustration_score > 30:
            suggestion = "You're doing great! Just convert the string to integer:\nresult = calculate_sum(5, int('3'))"
        else:
            suggestion = "Quick fix: Use int('3') to convert the string to integer"
        self.suggestion_text.insert("1.0", suggestion)
        # Highlight error line (line 4 in sample)
        self.highlight_error(4)
        # Voice encouragement if frustration is high
        if self.frustration_score > 70 and not self.voice_feedback_given:
            self.voice_feedback_given = True
            self.voice_engine.say("You're doing great! Take a deep breath and try again. You can do it!")
            self.voice_engine.runAndWait()
        elif self.frustration_score <= 70:
            self.voice_feedback_given = False
        # Log session
        self.log_session(emotion)

    def log_session(self, emotion):
        import datetime
        now = datetime.datetime.now().isoformat()
        avg_speed = np.mean(self.typing_speed_history) if self.typing_speed_history else 0
        code = self.code_text.get("1.0", tk.END).strip()
        suggestion = self.suggestion_text.get("1.0", tk.END).strip()
        with open(self.session_log_file, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([now, emotion, avg_speed, self.frustration_score, code, suggestion])

    def save_export(self):
        code = self.code_text.get("1.0", tk.END).strip()
        suggestion = self.suggestion_text.get("1.0", tk.END).strip()
        file_path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text files", "*.txt")])
        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("# Your Code\n\n")
                f.write(code + "\n\n")
                f.write("# Suggestions\n\n")
                f.write(suggestion + "\n")

    def run(self):
        self.root.mainloop()
    
    def __del__(self):
        self.is_running = False
        if hasattr(self, 'cap'):
            self.cap.release()
        keyboard.unhook_all()

if __name__ == "__main__":
    app = EmotionAnalyzer()
    app.run() 
from asyncio import subprocess
from datetime import datetime
import sys
import tempfile
from tkinter import Tk, simpledialog
from tkinter.filedialog import askdirectory
import os
import piexif
import shutil
import re
import requests
import base64

Format = "jpg"
Model = "gemma3:12b"
ApiUrl = "http://localhost:11434/api/chat"
BaseDir = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
Log_file = os.path.join(BaseDir, "log_file.txt")
Prompt_file = os.path.join(BaseDir, "prompt.txt")
ExifToolPath = os.path.join(BaseDir, "exiftool.exe")

def main():
    check_ollama()
    if not os.path.exists(ExifToolPath):
        exit_program("exiftool.exe not found next to the program.")

    Check_or_create_log()
    Check_or_create_prompt_file()

    location, date = ask_for_location_and_date()
    if not location or not date:
            exit_program("Location and date are required to proceed.")

    origin_path, destination_path = ask_for_folders()
    if not origin_path or not destination_path:
            exit_program("Origin and destination paths are required to proceed.")

    process_images(origin_path, destination_path, location, date)
    exit_program("Processing completed.")
    Write_to_log("Processing ended at: " + str(datetime.now()))


def check_ollama():
    try:
        requests.get("http://localhost:11434", timeout=5)
    except requests.RequestException:
        exit_program("Ollama is not running. Open Ollama and try again.")

def Check_or_create_log():
    with open(Log_file, "w", encoding="utf-8") as f:
                f.write("Debug log created.\nDate: " + str(datetime.now()) + "\n")

def Write_to_log(message):
    with open(Log_file, "a", encoding="utf-8") as f:
        f.write(message + "\n")

def Check_or_create_prompt_file():
    global Prompt
    if not os.path.exists(Prompt_file):
        with open(Prompt_file, "w", encoding="utf-8") as f:
            f.write(Prompt)
    else:
         with open(Prompt_file, "r", encoding="utf-8") as f:
            Prompt = f.read()

def ask_for_location_and_date():
    root = Tk()
    root.withdraw()  # Hide the main window
    location = simpledialog.askstring(
        "Location",
        "Please enter the location (city, country):",
        parent=root,
    )
    date = simpledialog.askstring(
        "Date",
        "Please enter the date (DD MM YY):",
        parent=root
    )
    root.destroy()  # Close the Tkinter window

    Write_to_log("Location entered: " + str(location) + "\nDate entered: " + str(date) + "\n")

    return location, date


def ask_for_folders():
    root = Tk()
    root.withdraw()  # Hide the main window
    origin_path = askdirectory(title='Select the origin path', parent=root)
    destination_path = askdirectory(title='Select the destiny path', parent=root)
    root.destroy()  # Close the Tkinter window

    Write_to_log("Origin path selected: " + str(origin_path) + "\nDestination path selected: " + str(destination_path) + "\n")

    return origin_path, destination_path


exceptions = []

def process_images(origin_path, destination_path, location, date):
    images = [p for p in os.listdir(origin_path) if p.lower().endswith(f".{Format}")]
    for image in images:
        try:
            image_path = os.path.join(origin_path, image)
            print(f"Processing image: {image_path}...")
            with open(image_path, "rb") as img_file:
                img_file_bytes = img_file.read()
            prompt=Prompt + f"\n{location}, {date}"

            response = generate_with_retry(img_file_bytes, prompt)
            text = response

            if not text:
                raise ValueError("Empty response from the model.")

            # Get the description and keywords from the response
            decription = re.search(
                r"SEO Description:\s*(?:\(Long\)\s*)?(.*?)\s*Keywords:", 
                text, 
                re.DOTALL
            )
            keyword = re.search(
                r"Keywords:\s*(.*)", 
                text, 
                re.DOTALL
            )

            Write_to_log("Image processed: " + str(image_path) + "\nFull response: \n" + str(text))

            if not decription or not keyword or not decription.group(1).strip() or not keyword.group(1).strip():
                raise ValueError("Failed to extract description or keywords from the response.")

            Write_to_log("\n************\nDescription obtained: " + str(decription.group(1).strip()) + "\nKeywords obtained: " + str(keyword.group(1).strip()) + 
                        "\n===============================================\n")

            # Save the metadata to the image
            write_metadata(image_path, decription.group(1).strip(), keyword.group(1).split(","))

            shutil.move(image_path, os.path.join(destination_path, image)) # Move the processed image to the destination folder
            print("Image processed successfully")

        except ApiError as e:
            if e.code == 404:
                exit_program(f"Model '{Model}' not found. Run: ollama pull {Model}")
            Write_to_log(f"ERROR {image_path}: {e}")
            exceptions.append((image_path, str(e)))

        except Exception as e:
            Write_to_log(f"ERROR {image_path}: {e}")
            exceptions.append((image_path, str(e)))
            continue

    if exceptions:
        print("Some images could not be processed. Check the log file for details.")


def write_metadata(image_path, description, keywords):
    description = " ".join(description.split())
    keywords = [k.strip() for k in keywords if k.strip()]

    args = ["-overwrite_original", "-m",
            # vacía lo antiguo
            "-IPTC:Keywords=", "-XMP-dc:Subject=", "-XMP-lr:HierarchicalSubject=",
            "-IPTC:ObjectName=", "-XMP-dc:Title=", "-XMP-dc:Description=",
            "-IPTC:Caption-Abstract="]
    for k in keywords:
        args += [f"-IPTC:Keywords={k}", f"-XMP-dc:Subject={k}"]
    args += [
        f"-EXIF:XPKeywords={'; '.join(keywords)}",
        f"-EXIF:XPTitle={description}",
        f"-XMP-dc:Title={description}",
        f"-EXIF:XPSubject={description}",
        f"-XMP-dc:Description={description}",
        f"-IPTC:Caption-Abstract={description[:2000]}",
        image_path,
    ]

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("\n".join(args))
        argfile = f.name
    try:
        result = subprocess.run(
            [ExifToolPath, "-charset", "utf8", "-charset", "filename=utf8", "-@", argfile],
            capture_output=True, text=True, encoding="utf-8")
    finally:
        os.remove(argfile)

    Write_to_log("ExifTool: " + result.stdout.strip() + " " + result.stderr.strip())
    if "1 image files updated" not in result.stdout:
        raise ValueError(f"ExifTool failed: {result.stdout} {result.stderr}")
    

class ApiError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code

def generate_with_retry(image_bytes, prompt, max_attempts=2):
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    payload = {
        "model": Model,
        "stream": False,
        "options": {"num_ctx": 8192, "temperature": 0.2},
        "messages": [{"role": "user", "content": prompt, "images": [b64]}],
    }

    for attempt in range(1, max_attempts + 1):
        try:
            r = requests.post(ApiUrl, json=payload, timeout=600)
        except requests.ConnectionError:
            raise ApiError(0, "Ollama is not running. Start it and try again.")
        except requests.RequestException as e:
            if attempt == max_attempts:
                raise ApiError(0, f"Network error: {e}")
            continue
        if r.status_code == 200:
            return r.json()["message"]["content"]
        raise ApiError(r.status_code, r.text)


def exit_program(message):
    print(message)
    input("Press Enter to exit...")
    raise SystemExit()

# ==========================

Prompt= """Your task is to generate accurate, SEO-optimized editorial metadata in perfect English following international stock photography standards for machine learning and press licensing.

GENERAL RULES
Everything must be written in English.
Output plain text only (no Markdown, tables or explanations).
Never mention, infer or use the filename.
Never invent information that cannot be seen in the image or that I have not provided.
Remain 100% objective, literal, and descriptive.
Do not use marketing buzzwords, opinions, promotional language, or subjective adjectives (e.g., do not use beautiful, stunning, amazing).
Do not speculate.
Include names of specific people, locations, events, or organizations when explicitly provided or visible.
Write naturally, focusing entirely on describing visible elements, shapes, environments, contexts, and editorial news elements.

EDITORIAL DESCRIPTION (MANDATORY FORMAT)
Create the description using this exact structure:

Who, what, where, and when written in the past tense for news context, followed by a literal and detailed objective description of the visual scene.
Example:
Madrid, Spain, August 25, 2026 A participant speaks during a press conference . A medium shot shows an individual standing at a wooden podium with a microphone, wearing a dark suit in a brightly lit auditorium. 
Rules:
Maximum 250 characters.
Past tense for the news event context, followed by present tense for visual details.
Neutral editorial style.
Describe only visible facts (people, actions, objects, locations, lighting, environment).
No opinions.
No speculation.
No filename.
Suitable for premium editorial stock photography and news agency archiving.

Requirements:
KEYWORDS
Generate between 35 and 45 keywords.

Rules:
English only.
Separate using commas.
No numbering.
No duplicates.
Most important keywords first.
Never use the filename.
STRICT RULE: Do not use hyphens (-), slashes (/), or any special characters within keywords (e.g., use "low angle" instead of "low-angle", "close up" instead of "close-up", "press conference" instead of "press-conference"). All keywords must consist only of letters and numbers separated by single spaces if they contain multiple words.
Distribute the keywords naturally between:
Country, city, or specific location name (if provided)
Specific event name or news context (if provided)
Main subject matter and people involved
Visible actions, gestures, and activities
Key visible objects, equipment, and attire
Editorial concepts (e.g., news, journalism, current events, documentary, reportage)
Technical camera framing and lighting terms if visible (use simple text without hyphens like low angle, close up, natural lighting, flash photography, daylight)
Additional relevant editorial search terms.

OUTPUT FORMAT
SEO Description: (Long)
[description]

Keywords:
keyword1, keyword2, keyword3...
_
INFORMATION PROVIDED

"""

# ==========================

if __name__ == "__main__":
    main()
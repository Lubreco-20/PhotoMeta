# PhotoMetadata

A Windows program that automatically writes **titles** and **tags** to the properties of JPG photos.

For each photo in a folder, the program passes it to an AI model with vision that runs **on your own computer** (using [Ollama](https://ollama.com)), obtains a description and a list of keywords, saves them to the image, and moves the photo to another folder. Images are processed locally through Ollama. The program does not upload photos to external AI services.

## What it does exactly

1. It asks for a **location** and a **date**, which are used for all photos in that run.
2. It asks for a **source folder** (raw photos) and a **destination folder**.
3. For each `.jpg` in the source folder:
  - it is sent to the model along with the prompt, location, and date;
  - Extract the description (`SEO Description`) and tags (`Keywords`) from the response;
  - Write the description in the **Title** field and the tags in the **Tags** field of the image;
  - Move the photo to the destination folder.
4. When finished, notify if any photos failed.

The data can be viewed in Windows Explorer: right-click on the photo → **Properties** → **Details** tab.

## Requirements

- Windows.
- [Ollama](https://ollama.com) installed and open (icon in the system tray).
- The downloaded model. From PowerShell or CMD, run the following command once: 
``
ollama pull gemma3:12b
``
- A computer with a good graphics card. The 12 billion parameter model requires significant video memory; it will work without a suitable GPU, but much more slowly.
- Photos in **JPG** format.

## Usage

1. Open Ollama and verify that it is running.
2. Run `PhotoMetadata.exe`.
3. Enter the location (in `city, country` format) and the date (in `DD MM YY` format).
4. Select the source folder and then the destination folder.
5. Wait. The console will show which photo is being processed. The first one takes longer because the model is being loaded into memory.
6. When finished, press Enter to close.

## Files created by the program

These are created along with the `.exe` file (save it in a regular folder, such as the Desktop or Documents, not in `Program Files`):

| File | Purpose |
`log_file.txt` | Log of processing and errors. |
`prompt.txt` | The prompt sent to the model. It can be edited. |

### Editing the Prompt

If you change `prompt.txt`, the program will use the new version on the next run. Keep in mind:

- **Do not change the output format** (the `SEO Description:` and `Keywords:` tags and their order). The program searches for these exact texts to extract the data; if you remove or change them, the photos will return an error.
- If a new version of the program is released with a different prompt, delete your `prompt.txt` file so that it is regenerated with the new one.

## Important before using it

- **The original photos are modified and moved** to the destination folder. If you want to keep the originals intact, make a copy first.
- Photos that fail **remain in the source folder**, so you can run the program again on that folder to retry them.
- It is intended for photos **without a title or previous tags**. It only writes to Windows (EXIF) fields. If a photo already has tags written by other programs (in IPTC or XMP blocks), these are not deleted and may appear mixed with the new ones in Explorer.
- It only processes `.jpg` files.

## Common Problems

| Message | What to Do |
`Ollama is not running` | Open Ollama and run the program again. |
`Model 'gemma3:12b' not found` | Run `ollama pull gemma3:12b` in a console. |
`Failed to extract description or keywords` | The model did not respond in the expected format. Check `log_file.txt` and verify that `prompt.txt` maintains the output format. |
| Very slow | Depends on the graphics card. Check that Ollama is using the GPU and close other resource-intensive programs. |
Windows blocks the `.exe` file ("Windows protected your PC") | *More information* → *Run anyway*. On company computers, antivirus software or IT policies may prevent it. |

## For developers

**Dependencies** 
Python 3.x is required.

Install the dependencies:
```
python -m venv .venv
```

Activate the environment on Windows:
```
.venv\Scripts\activate
```

Install the project dependencies
```
pip install -r requirements.txt
```

**Runin from source**
```
python PhotoMeta/PhotoMetadata.py
```

**Building the executable**
```
pip install pyinstaller
```

**Compile the executable**, from the project root and with the virtual environment enabled:

```
pyinstaller --clean --onefile PhotoMetadata.py
```

The executable will be generated in the `dist/` directory. `--noconsole` is intentionally omitted because the application displays processing information and messages in the console.

**Configuration** (constants at the beginning of `PhotoMetadata.py`):

- `Model`: The name of the Ollama model. It must match one downloaded (`ollama list`) and be a model that supports images.
- `ApiUrl`: The address of the local Ollama API (`http://localhost:11434/api/chat`).
- `Format`: The file extension of the images to be processed.

**Technical Notes**

- The request to Ollama uses `"stream": False` and an extended context (`num_ctx`: 8192), because the prompt is long and the default value might truncate it.
- Metadata is written using `piexif` in the EXIF ​​fields `XPTitle` and `XPKeywords` (encoded in UTF-16, with tags separated by semicolons). Writing to IPTC/XMP would require a tool like ExifTool.
- Model names change frequently; if the model changes, it's advisable to try again with photos that respect the output format.
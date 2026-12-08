# PhotoMetadata

A Windows program that automatically writes the **title**, **description** and **tags** of JPG photos.

For each photo in a folder, the program passes it to an AI model with vision that runs **on your own computer** (using [Ollama](https://ollama.com)), obtains a description and a list of keywords, saves them in the image, and moves the photo to another folder. Images are processed locally through Ollama. The program does not upload photos to external AI services.

## What it does exactly

1. It asks for a **location** and a **date**, which are used for all photos in that run.
2. It asks for a **source folder** (unprocessed photos) and a **destination folder**.
3. For each `.jpg` in the source folder:
   - it is sent to the model along with the prompt, the location and the date;
   - the description (`SEO Description`) and the tags (`Keywords`) are extracted from the response;
   - the description and the tags are written in the image metadata (see the table below);
   - the photo is moved to the destination folder.
4. When finished, it reports whether any photos failed.

The data can be viewed in Windows Explorer: right-click on the photo → **Properties** → **Details** tab.

## What is written in each photo

The program uses [ExifTool](https://exiftool.org) to write in the three metadata blocks that programs usually read (EXIF, XMP and IPTC), so the result is consistent everywhere:

| Data | Where it is written |
|---|---|
| Title | EXIF `XPTitle` and XMP `dc:Title` |
| Description (shown as *Subject* in Windows) | EXIF `XPSubject`, XMP `dc:Description` and IPTC `Caption-Abstract` |
| Tags | EXIF `XPKeywords`, XMP `dc:Subject` and IPTC `Keywords` |

Any title, description or tags that the photo already had in those fields (including Lightroom hierarchical keywords) are **removed and replaced** by the new ones. The old IPTC title is deleted but not rewritten, because that field only accepts 64 characters. Everything else (author, copyright, date, camera data...) is left untouched.

## Requirements

- Windows.
- [Ollama](https://ollama.com) installed and open (icon in the system tray).
- The downloaded model. From PowerShell or CMD, once:
  ```
  ollama pull gemma3:12b
  ```
- A computer with a good graphics card. The 12 billion parameter model needs a lot of video memory; it works without a suitable GPU, but much more slowly.
- Photos in **JPG** format.

## What the program folder must contain

The program needs ExifTool next to it. ExifTool does not need to be installed: it is just a file and a folder.

```
PhotoMetadata/
├── PhotoMetadata.exe
├── exiftool.exe
└── exiftool_files/
```

The `exiftool_files` folder is required: `exiftool.exe` does not work without it. Keep the three items together, in a regular folder (such as the Desktop or Documents, not `Program Files`).

To get ExifTool, download the Windows executable from [exiftool.org](https://exiftool.org), unzip it, and rename `exiftool(-k).exe` to `exiftool.exe`.

## Usage

1. Open Ollama and verify that it is running.
2. Run `PhotoMetadata.exe`.
3. Enter the location (format `city, country`) and the date (format `DD MM YY`).
4. Select the source folder and then the destination folder.
5. Wait. The console shows which photo is being processed. The first one takes longer because the model is being loaded into memory.
6. When finished, press Enter to close.

## Files created by the program

These are created next to the `.exe`:

| File | Purpose |
|---|---|
| `log_file.txt` | Log of the processing and of the errors. It is created again on every run, so copy it somewhere else if you need to keep it. |
| `prompt.txt` | The prompt sent to the model. It can be edited. |

### Editing the prompt

If you change `prompt.txt`, the program uses the new version on the next run. Keep in mind:

- **Do not change the output format** (the `SEO Description:` and `Keywords:` labels and their order). The program searches for these exact texts to extract the data; if you remove or change them, the photos will fail.
- If a new version of the program is released with a different prompt, delete your `prompt.txt` so that it is generated again with the new one.

## Important before using it

- **The original photos are modified and moved** to the destination folder, and ExifTool does not keep a backup copy. If you want to keep the originals intact, make a copy first.
- Photos that fail **stay in the source folder**, so you can run the program again on that folder to retry them.
- Existing titles, descriptions and tags in the photos are **overwritten** (see above).
- Only `.jpg` files are processed.

## Common problems

| Message or symptom | What to do |
|---|---|
| `Ollama is not running` | Open Ollama and run the program again. |
| `Model 'gemma3:12b' not found` | Run `ollama list` in a console. If the model is not listed, run `ollama pull gemma3:12b`. This can happen even if the model files are on disk, if the model is not registered in Ollama. |
| `exiftool.exe not found next to the program` | Put `exiftool.exe` and the `exiftool_files` folder in the same folder as the program. |
| `ExifTool failed` in `log_file.txt` | Check that the `exiftool_files` folder is next to `exiftool.exe`, and that the photo is not open in another program or read-only. The log includes the message returned by ExifTool. |
| `Failed to extract description or keywords` | The model did not answer in the expected format. Check `log_file.txt` and verify that `prompt.txt` keeps the output format. |
| Very slow | It depends on the graphics card. Check that Ollama is using the GPU and close other heavy programs. |
| Windows blocks the `.exe` ("Windows protected your PC") | *More info* → *Run anyway*. On company computers, the antivirus or IT policies may prevent it. |

## For developers

**Dependencies**

Python 3.x is required. The only external library is `requests` (`tkinter`, `subprocess`, `re`, `base64`... come with Python). ExifTool is a separate program.

Create and activate the virtual environment:

```
python -m venv .venv
.venv\Scripts\activate
```

Install the dependencies:

```
pip install -r requirements.txt
```

**Run from source**

Put `exiftool.exe` and the `exiftool_files` folder in the same folder as `PhotoMetadata.py`, and run:

```
python PhotoMeta/PhotoMetadata.py
```

**Build the executable**

```
pip install pyinstaller
pyinstaller --clean --onefile PhotoMetadata.py
```

Run the command from the folder that contains `PhotoMetadata.py` (adjust the path if you run it from another folder). The executable is generated in the `dist/` folder. `--noconsole` is intentionally omitted because the application shows its progress and messages in the console.

ExifTool is not packed inside the `.exe`: copy `exiftool.exe` and `exiftool_files` next to `dist/PhotoMetadata.exe` to test it and to distribute it.

**Configuration** (constants at the beginning of `PhotoMetadata.py`):

- `Model`: the name of the Ollama model. It must match one that is downloaded (`ollama list`) and the model must support images.
- `ApiUrl`: the address of the local Ollama API (`http://localhost:11434/api/chat`).
- `Format`: the file extension of the images to process.
- `ExifToolPath`: where the program looks for `exiftool.exe` (next to the executable by default).

**Technical notes**

- The request to Ollama uses `"stream": False` and an extended context (`num_ctx`: 8192), because the prompt is long and the default value may truncate it.
- The metadata is written with a single ExifTool call per photo, using a temporary UTF-8 arguments file so that accents and special characters are kept. The old title, description and tags are cleared first and the new ones are written afterwards (`-overwrite_original`).
- Model names change often; if the model is changed, test again with a few photos to check that it still respects the output format.
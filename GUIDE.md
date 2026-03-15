# Command & Usage Guide

Quick reference for setting up, running, and troubleshooting the Google Photos Metadata Fixer.

---

## Prerequisites

### Python

Verify Python 3.10+ is installed:

```bash
python3 --version
```

### Install dependencies

```bash
cd /path/to/google-photos-metadata-fixer
pip3 install -r requirements.txt
```

### Optional tools (recommended)

These enable full embedded metadata writing for HEIC and video files.

**ExifTool:**

```bash
# macOS
brew install exiftool

# Ubuntu / Debian
sudo apt install libimage-exiftool-perl

# Verify
exiftool -ver
```

**FFmpeg:**

```bash
# macOS
brew install ffmpeg

# Ubuntu / Debian
sudo apt install ffmpeg

# Verify
ffmpeg -version
```

---

## Running the App

### Launch the GUI

```bash
python3 main.py
```

This opens a desktop window. Use the **Browse** button to pick your Google Takeout folder, then click **Start Processing**.

### Run processing from the command line (without GUI)

You can also script the processing directly in Python:

```python
from pathlib import Path
from processor import process_folder

summary = process_folder(
    Path("/Users/you/Downloads/Takeout"),
    log=print,
    progress=lambda cur, tot: print(f"  [{cur}/{tot}]"),
)

print(f"Processed: {summary.processed}")
print(f"Pending:   {summary.pending}")
```

---

## Step-by-Step Workflow

### 1. Export from Google Takeout

1. Go to [https://takeout.google.com](https://takeout.google.com)
2. Deselect all, then select only **Google Photos**
3. Choose your export format (`.zip` or `.tgz`)
4. Download and extract the archive

You will get a folder structure like:

```
Takeout/
  Google Photos/
    Album Name/
      IMG_1234.jpg
      IMG_1234.jpg.supplemental-metadata.json
      VID_2001.mp4
      VID_2001.mp4.supplemental-metadata.json
      metadata.json
```

### 2. Run the fixer

```bash
python3 main.py
```

- Click **Browse** and select the folder containing your photos (e.g. `Takeout/Google Photos/Album Name`)
- Click **Start Processing**
- Wait for the progress bar to complete

### 3. Check the output

Two folders are created next to the input folder:

```
Album Name_processed/    # Ready to import into Apple Photos
Album Name_pending/      # Files with issues + CSV report
```

### 4. Import into Apple Photos (on Mac)

1. Open **Apple Photos**
2. Go to **File > Import...**
3. Select the `_processed` folder
4. All photos and videos will appear with their correct original dates

### 5. Transfer to iPhone via AirDrop

If you want the photos on your iPhone (they will go straight into the Apple Photos library):

1. On your Mac, open **Finder** and navigate to the `_processed` folder
2. Select the files you want to send — use **Cmd + A** to select all
3. Right-click and choose **Share > AirDrop**, or click the **Share** button in the Finder toolbar and select **AirDrop**
4. Your iPhone should appear as a target (make sure AirDrop is enabled on both devices)
5. Click your iPhone to start the transfer
6. On your iPhone, tap **Accept** when the AirDrop prompt appears
7. The photos and videos will land directly in the **Photos** app with the correct dates

**Tips for large transfers:**

- AirDrop works best over Wi-Fi. Keep both devices on the same network and close together.
- For very large batches (thousands of files), send in smaller groups (500-1000 at a time) to avoid AirDrop timeouts.
- Alternatively, connect your iPhone to your Mac with a USB cable, open **Finder > iPhone > Photos**, and drag the files directly — this is faster and more reliable for large transfers.

**Other ways to get photos onto your iPhone:**

| Method | How | Best for |
|--------|-----|----------|
| AirDrop | Finder > Share > AirDrop | Quick transfers, small to medium batches |
| USB cable | Finder > iPhone sidebar > drag files | Large batches, most reliable |
| iCloud Photos | Enable iCloud Photos on Mac and iPhone, import into Photos on Mac | Automatic sync, no manual transfer needed |
| Shared Album | Photos > New Shared Album > add files | Sharing with family members too |

---

## Output Folders

| Folder | Contents |
|--------|----------|
| `<input>_processed/` | Files with corrected metadata, preserving subfolder structure |
| `<input>_pending/` | Files that could not be processed (only created if needed) |
| `<input>_pending/processing_summary.csv` | CSV report listing every issue |

---

## CSV Report Columns

| Column | Description |
|--------|-------------|
| File Name | Name of the media file |
| File Path | Relative path within the input folder |
| Issue Type | Category: `Missing JSON`, `Invalid JSON`, `Missing Timestamp`, `Metadata Write Error` |
| Details | Human-readable explanation |

---

## Common Issues & Fixes

### "Invalid folder" error when selecting a path

Some Google Takeout folders have trailing spaces in their names (e.g., `Jay `). Use the **Browse** button instead of pasting the path manually — the file picker handles special characters correctly.

### Photos still show wrong dates in Apple Photos

- Make sure you are importing from the `_processed` folder, not the original
- For HEIC and video files, install `exiftool` for best results:
  ```bash
  brew install exiftool
  ```
- Without `exiftool`, the app sets file-system timestamps which Apple Photos uses as a fallback — but embedded EXIF is more reliable

### Many files going to pending with "Missing JSON"

Google Takeout may split exports across multiple `.zip` files. Make sure all parts are extracted into the same folder so each media file sits alongside its JSON sidecar.

### Processing is slow on large archives

This is expected for archives with tens of thousands of files. The app processes files one at a time to keep memory usage low. You can monitor progress in the log window. Use the **Cancel** button if needed.

### App window freezes

The processing runs in a background thread so the window should stay responsive. If it does freeze briefly, it is likely during the initial folder scan (counting files). Wait a few seconds — it will recover.

---

## Supported File Types

### Photos
`.jpg` `.jpeg` `.png` `.heic` `.heif` `.tiff` `.tif`

### Videos
`.mp4` `.mov` `.m4v` `.avi`

---

## JSON Sidecar Matching Priority

The tool tries these patterns to find the JSON metadata for each media file:

| # | Pattern | Example |
|---|---------|---------|
| 1 | `<file>.supplemental-metadata.json` | `IMG_1234.jpg.supplemental-metadata.json` |
| 2 | `<file>.json` | `IMG_1234.jpg.json` |
| 3 | `<stem>.json` | `IMG_1234.json` |
| 4 | Prefix match (truncated names) | `IMG_longname.jpeg.supplemental-m.json` |
| 5 | Title field match inside JSON | Reads `"title"` from nearby JSON files |

---

## Project Files

| File | Purpose |
|------|---------|
| `main.py` | App entry point — run this |
| `gui.py` | Desktop UI (Tkinter) |
| `processor.py` | Scanning, matching, routing files |
| `metadata_writer.py` | Writing metadata per format |
| `utils.py` | Shared helpers, constants, models |
| `requirements.txt` | Python dependencies |
| `README.md` | Project overview for GitHub |
| `GUIDE.md` | This file — usage guide |

# Photo Metadata Fixer

**Fix broken dates on your Google Photos exports so they import perfectly into Apple Photos.**

When you download your photos from Google using [Google Takeout](https://takeout.google.com/), the dates and timestamps are stored in separate JSON files instead of inside the actual photos and videos. This means when you import them into Apple Photos, everything shows up as January 1, 1970.

This tool reads those JSON files, writes the correct dates back into your photos and videos, and gives you a clean folder ready to import.

---

## Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/Nikhil3gitt/Photo_metadata_fixer.git
cd Photo_metadata_fixer

# 2. Install dependencies
pip3 install -r requirements.txt

# 3. Run the app
python3 main.py
```

A desktop window opens. Pick your Google Takeout folder, click **Start Processing**, and wait for it to finish.

---

## How It Works

```
Google Takeout folder          What the tool does              Output
---------------------          ------------------              ------

IMG_1234.jpg          --->     Reads the JSON sidecar   --->   IMG_1234.jpg
IMG_1234.jpg.json              Extracts the timestamp          (with correct EXIF dates)
                               Writes it into the photo
VID_2001.mp4          --->     Same for videos          --->   VID_2001.mp4
VID_2001.mp4.json                                              (with correct creation date)

Files without JSON     --->    Moved to pending folder  --->   processing_summary.csv
                               with a report of issues
```

---

## Step-by-Step Guide

### 1. Download your photos from Google

1. Go to [takeout.google.com](https://takeout.google.com/)
2. Deselect everything, then check **Google Photos** only
3. Export and download the `.zip` file(s)
4. Extract the archive — you'll get folders with photos and `.json` files side by side

### 2. Run the tool

```bash
python3 main.py
```

- Click **Browse** and pick the folder with your photos
- Click **Start Processing**
- Watch the progress bar and log as each file is fixed

### 3. Check the results

The tool creates an output folder next to your input:

```
YourFolder_processed/     <-- Fixed files, ready to import
YourFolder_pending/       <-- Files that had issues + CSV report
```

The `_pending` folder only appears if some files couldn't be processed.

### 4. Import into Apple Photos on Mac

1. Open **Photos** on your Mac
2. Go to **File > Import...**
3. Select the `_processed` folder
4. Done — all your photos now show the correct dates

### 5. Get the photos on your iPhone

**Option A — AirDrop (quickest for smaller batches):**
1. In Finder, open the `_processed` folder
2. Select files (**Cmd + A** for all)
3. Right-click > **Share > AirDrop** > tap your iPhone
4. Accept on your iPhone — photos go straight into the Photos app

**Option B — USB cable (best for large libraries):**
1. Connect your iPhone to your Mac with a cable
2. Open **Finder**, click your iPhone in the sidebar
3. Drag files from the `_processed` folder into the Photos section

**Option C — iCloud (fully automatic):**
If iCloud Photos is enabled on both devices, just import into Photos on your Mac and everything syncs to your iPhone automatically.

---

## What File Types Are Supported?

| Photos | Videos |
|--------|--------|
| `.jpg` `.jpeg` | `.mp4` |
| `.png` | `.mov` |
| `.heic` `.heif` | `.m4v` |
| `.tiff` `.tif` | `.avi` |

---

## How JSON Sidecar Matching Works

Google Takeout names the JSON metadata files differently depending on the export. This tool handles all known patterns:

| Pattern | Example |
|---------|---------|
| Full supplemental name | `IMG_1234.jpg.supplemental-metadata.json` |
| Simple sidecar | `IMG_1234.jpg.json` |
| Stem only | `IMG_1234.json` |
| Truncated filenames | `IMG_longname.jpeg.supplemental-m.json` |
| Sibling match (live photos) | Uses `IMG_1234.JPG`'s JSON for `IMG_1234.MP4` too |
| Title field inside JSON | Falls back to reading the `"title"` field |

---

## Optional: Install ExifTool (Recommended)

For the best results with HEIC photos and videos, install ExifTool:

```bash
# macOS
brew install exiftool

# Linux
sudo apt install libimage-exiftool-perl
```

Without it, the tool still works — it sets file-system timestamps as a fallback. But embedded EXIF metadata is more reliable for Apple Photos.

---

## If Something Goes Wrong

**Files showing up in the pending folder?**
Open `processing_summary.csv` inside the `_pending` folder. It tells you exactly what went wrong for each file:

| Issue Type | What It Means |
|------------|---------------|
| Missing JSON | No matching JSON sidecar found for this file |
| Invalid JSON | The JSON file exists but is corrupted |
| Missing Timestamp | The JSON has no date information |
| Metadata Write Error | Couldn't write the date into the file |

**Common causes:**
- Google Takeout splits large exports across multiple `.zip` files — make sure you extract all of them into the same folder
- Some files (screenshots, downloads) may not have a `photoTakenTime` in their JSON

---

## Project Structure

```
main.py              # Run this to start the app
gui.py               # Desktop UI (Tkinter)
processor.py         # Scans folders, matches JSON files, routes output
metadata_writer.py   # Writes dates into photos and videos
utils.py             # Shared helpers and data models
requirements.txt     # Python dependencies
GUIDE.md             # Detailed command reference and troubleshooting
```

---

## How Dates Are Written Per Format

| Format | Method | What Gets Written |
|--------|--------|-------------------|
| JPEG / TIFF | piexif (pure Python) | DateTimeOriginal, DateTimeDigitized, DateTime |
| HEIC / HEIF | exiftool (if installed) | DateTimeOriginal, CreateDate, ModifyDate |
| PNG | File timestamp | Modified date |
| MP4 / MOV / M4V | exiftool or ffmpeg | CreateDate, ModifyDate, creation_time |
| Everything | File timestamp (always) | Modified date as fallback |

---

## Dependencies

| Package | What It Does |
|---------|-------------|
| [Pillow](https://pypi.org/project/Pillow/) | Image handling |
| [piexif](https://pypi.org/project/piexif/) | Reads and writes EXIF data in JPEG/TIFF |
| tkinter | GUI framework (comes with Python) |

---

## License

MIT

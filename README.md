# ArcGIS Pro Claude WebScraper

An ArcGIS Pro Python Toolbox that:
1. Fetches any public webpage
2. Opens an AI chat window (Claude by Anthropic) to discuss what location data to extract
3. Geocodes addresses via ArcGIS Online / OpenStreetMap Nominatim
4. Creates a point feature class

---

## Setup (one-time)

### 1. Install Python dependencies

Open **ArcGIS Pro Python Command Prompt** (Start Menu → ArcGIS → Python Command Prompt) and run:

```
pip install -r requirements.txt
```

### 2. Add the toolbox to ArcGIS Pro

1. Open ArcGIS Pro
2. In the **Catalog pane** → right-click **Toolboxes** → **Add Toolbox**
3. Browse to `WebScraperGeoTool.pyt` and click **OK**

---

## Usage

1. Open the **Geoprocessing** pane → find **Web to Feature Class** under **Web Scraper Geo Tool**
2. Fill in the parameters:
   - **Input URL** — any public webpage (e.g. a restaurant directory, event listing)
   - **Anthropic API Key** — your key from [console.anthropic.com](https://console.anthropic.com)
   - **Claude Model** — `claude-sonnet-4-6` (default), `claude-opus-4-6`, or `claude-haiku-4-5-20251001`
   - **Output Feature Class** — path inside a GDB, e.g. `C:\GIS\MyProject.gdb\WebResults`
3. Click **Run**
4. A chat window opens — talk to Claude about what you want to extract
5. When satisfied, click **Create Feature Class**
6. The feature class is added to your map automatically

---

## Project structure

```
WebScraperGeoTool/
├── WebScraperGeoTool.pyt       ← ArcGIS Pro Toolbox (add this)
├── requirements.txt
└── src/
    ├── web_fetcher.py          ← URL fetching + HTML parsing
    ├── ai_client.py            ← Claude AI conversation + JSON extraction
    ├── geocoder.py             ← ArcGIS Online / Nominatim geocoding
    ├── feature_builder.py      ← arcpy feature class creation
    └── chat_window.py          ← Tkinter chat UI
```

---

## Requirements

- ArcGIS Pro 3.x (provides `arcpy` and `arcgis`)
- Python 3.9+ (bundled with ArcGIS Pro)
- An [Anthropic API key](https://console.anthropic.com)

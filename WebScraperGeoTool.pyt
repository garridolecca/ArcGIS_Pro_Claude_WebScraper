"""
WebScraperGeoTool.pyt
ArcGIS Pro Python Toolbox — Web Scraper + Claude AI Geo Extractor

Add this file to an ArcGIS Pro project via:
  Catalog pane → right-click Toolboxes → Add Toolbox → select this .pyt file

Author  : WebScraperGeoTool
Requires: requests, beautifulsoup4, anthropic  (see requirements.txt)
          arcpy and arcgis are provided by ArcGIS Pro's Python environment.
"""

import sys
import os

# arcpy is injected by ArcGIS Pro when loading a .pyt toolbox.
# The explicit import below makes IDEs and linters happy.
try:
    import arcpy
except ImportError:
    arcpy = None  # allows syntax-checking outside ArcGIS Pro

# Ensure the src/ package next to this .pyt is importable
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)


class Toolbox:
    def __init__(self):
        self.label   = "Web Scraper Geo Tool"
        self.alias   = "webscraper"
        self.tools   = [WebToFeatureClass]


# ---------------------------------------------------------------------------
# Tool: WebToFeatureClass
# ---------------------------------------------------------------------------

class WebToFeatureClass:
    """Fetch a webpage, chat with AI to choose what to extract, create a feature class."""

    def __init__(self):
        self.label       = "Web to Feature Class"
        self.description = (
            "Fetches a webpage, uses Claude AI to interactively determine "
            "what location data to extract, geocodes addresses, and creates a "
            "point feature class."
        )
        self.canRunInBackground = False  # Must be False: Tkinter needs the main thread

    # ------------------------------------------------------------------
    # Parameters
    # ------------------------------------------------------------------

    def getParameterInfo(self):
        params = []

        # 0 — Input URL
        p_url = arcpy.Parameter(
            displayName="Input URL",
            name="in_url",
            datatype="GPString",
            parameterType="Required",
            direction="Input",
        )
        p_url.value = ""
        params.append(p_url)

        # 1 — Anthropic API Key (masked)
        p_key = arcpy.Parameter(
            displayName="Anthropic API Key",
            name="anthropic_api_key",
            datatype="GPStringHidden",
            parameterType="Required",
            direction="Input",
        )
        params.append(p_key)

        # 2 — Claude Model
        p_model = arcpy.Parameter(
            displayName="Claude Model",
            name="claude_model",
            datatype="GPString",
            parameterType="Required",
            direction="Input",
        )
        p_model.filter.type = "ValueList"
        p_model.filter.list = [
            "claude-sonnet-4-6",
            "claude-opus-4-6",
            "claude-haiku-4-5-20251001",
        ]
        p_model.value = "claude-sonnet-4-6"
        params.append(p_model)

        # 3 — Output Feature Class
        p_out = arcpy.Parameter(
            displayName="Output Feature Class",
            name="out_feature_class",
            datatype="DEFeatureClass",
            parameterType="Required",
            direction="Output",
        )
        params.append(p_out)

        return params

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    def updateMessages(self, parameters):
        url_param = parameters[0]
        if url_param.value:
            val = str(url_param.value).strip()
            if not (val.startswith("http://") or val.startswith("https://")):
                url_param.setErrorMessage(
                    "URL must start with http:// or https://"
                )
        return

    # ------------------------------------------------------------------
    # Execute
    # ------------------------------------------------------------------

    def execute(self, parameters, messages):
        # --- Read parameters ---
        url         = parameters[0].valueAsText.strip()
        api_key     = parameters[1].valueAsText
        model       = parameters[2].valueAsText.strip()
        output_path = parameters[3].valueAsText

        # --- Force reload of src modules (ArcGIS Pro caches imports across runs) ---
        import sys, importlib
        for _mod in list(sys.modules.keys()):
            if _mod.startswith("src"):
                del sys.modules[_mod]
        importlib.invalidate_caches()

        # --- Import project modules ---
        from src.web_fetcher     import fetch_page
        from src.ai_client       import ClaudeAIClient
        from src.chat_window     import ChatWindow
        from src.geocoder        import enrich_locations
        from src.feature_builder import create_feature_class

        # ── Step 1: Fetch webpage ──────────────────────────────────────
        arcpy.AddMessage(f"Fetching: {url}")
        try:
            page_data = fetch_page(url)
        except Exception as exc:
            arcpy.AddError(f"Failed to fetch URL: {exc}")
            return

        arcpy.AddMessage(
            f"  Page title : {page_data['title']}\n"
            f"  Text length: {len(page_data['text'])} chars\n"
            f"  JSON-LD    : {len(page_data['json_ld'])} object(s)\n"
            f"  Geo meta   : {page_data['meta_geo'] or 'none'}"
        )

        # ── Step 2: Initial AI analysis ────────────────────────────────
        arcpy.AddMessage(f"Connecting to Claude ({model}) and analyzing page…")
        try:
            ai_client = ClaudeAIClient(api_key, model)
            opening   = ai_client.analyze_page(page_data)
        except Exception as exc:
            arcpy.AddError(f"Claude API error: {exc}")
            return

        arcpy.AddMessage("  AI analysis ready — opening chat window…")

        # ── Step 3: Interactive chat (Tkinter, blocks here) ────────────
        chat_win = ChatWindow(ai_client, opening)
        chat_win.run()  # blocks until window closes

        locations = chat_win.extracted_locations
        if not locations:
            arcpy.AddWarning("No locations extracted — feature class was not created.")
            return

        arcpy.AddMessage(f"  AI extracted {len(locations)} location(s).")

        # ── Step 4: Geocode missing coordinates ────────────────────────
        needs_geocode = sum(
            1 for loc in locations
            if loc.get("lat") is None or loc.get("lon") is None
        )
        if needs_geocode:
            arcpy.AddMessage(
                f"  Geocoding {needs_geocode} location(s) via ArcGIS Online…"
            )
            locations = enrich_locations(
                locations,
                progress_callback=arcpy.AddMessage,
            )
        else:
            arcpy.AddMessage("  All locations have coordinates — skipping geocoding.")

        # ── Step 5: Create feature class ───────────────────────────────
        try:
            create_feature_class(
                locations,
                output_path,
                progress_callback=arcpy.AddMessage,
            )
        except Exception as exc:
            arcpy.AddError(f"Failed to create feature class: {exc}")
            return

        arcpy.AddMessage(f"\nDone! Feature class created at:\n  {output_path}")

    def postExecute(self, parameters):
        return


# ---------------------------------------------------------------------------
# Allow running this .pyt as a plain Python script (no ArcGIS Pro UI)
# for quick smoke-testing of the non-arcpy modules.
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("WebScraperGeoTool.pyt — use this file as an ArcGIS Pro toolbox.")
    print("To test individual modules, run them directly from the src/ folder.")

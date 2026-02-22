"""
feature_builder.py
Creates an ArcGIS point feature class from a list of location dicts.
"""

import os
import re

# arcpy is only available inside ArcGIS Pro
try:
    import arcpy
    _ARCPY_AVAILABLE = True
except ImportError:
    _ARCPY_AVAILABLE = False

# Fields that are handled specially (geometry) and should not become attributes
_SKIP_KEYS = {"lat", "lon"}

# Max length for text fields
_TEXT_LEN = 255


def _safe_field_name(name: str) -> str:
    """Convert a dict key to a valid ArcGIS field name (max 64 chars)."""
    name = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    if name and name[0].isdigit():
        name = "f_" + name
    return name[:64]


def _collect_field_names(locations: list[dict]) -> list[str]:
    """
    Collect every attribute key that appears across all locations,
    excluding geometry keys.
    """
    seen = []
    seen_set = set()
    for loc in locations:
        for key in loc:
            if key not in _SKIP_KEYS and key not in seen_set:
                seen.append(key)
                seen_set.add(key)
    return seen


def create_feature_class(
    locations: list[dict],
    output_path: str,
    progress_callback=None,
) -> str:
    """
    Create a WGS-84 point feature class at output_path.

    Parameters
    ----------
    locations       : list of dicts with at least 'lat' and 'lon' keys
    output_path     : full path to the output feature class
                      e.g. C:/GIS/MyProject.gdb/WebResults
    progress_callback : optional callable(msg: str) for status updates

    Returns
    -------
    output_path on success
    """
    if not _ARCPY_AVAILABLE:
        raise RuntimeError(
            "arcpy is not available. Run this tool from within ArcGIS Pro."
        )

    def log(msg):
        if progress_callback:
            progress_callback(msg)
        else:
            arcpy.AddMessage(msg)

    # Split workspace from feature class name
    workspace = os.path.dirname(output_path)
    fc_name   = os.path.basename(output_path)

    # Validate: only keep locations with valid coordinates
    valid = [
        loc for loc in locations
        if loc.get("lat") is not None and loc.get("lon") is not None
    ]
    skipped = len(locations) - len(valid)
    if skipped:
        log(f"  Skipping {skipped} location(s) with missing coordinates.")

    if not valid:
        raise ValueError("No locations with valid coordinates to create a feature class.")

    log(f"Creating feature class '{fc_name}' with {len(valid)} features...")

    # Delete existing FC if present
    if arcpy.Exists(output_path):
        arcpy.management.Delete(output_path)
        log("  Deleted existing feature class.")

    # Create the feature class (WGS-84)
    sr = arcpy.SpatialReference(4326)
    arcpy.management.CreateFeatureclass(
        out_path=workspace,
        out_name=fc_name,
        geometry_type="POINT",
        spatial_reference=sr,
    )

    # Determine attribute fields
    attr_keys = _collect_field_names(valid)
    field_map  = {key: _safe_field_name(key) for key in attr_keys}

    for key in attr_keys:
        arcpy.management.AddField(
            in_table=output_path,
            field_name=field_map[key],
            field_type="TEXT",
            field_length=_TEXT_LEN,
            field_alias=key,
        )

    log(f"  Added {len(attr_keys)} attribute field(s).")

    # Insert features
    insert_fields = ["SHAPE@XY"] + [field_map[k] for k in attr_keys]

    with arcpy.da.InsertCursor(output_path, insert_fields) as cursor:
        for loc in valid:
            xy = (float(loc["lon"]), float(loc["lat"]))
            row = [xy] + [
                str(loc.get(k, "") or "")[:_TEXT_LEN] for k in attr_keys
            ]
            cursor.insertRow(row)

    log(f"  Feature class created successfully: {output_path}")
    return output_path

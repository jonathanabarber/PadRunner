"""Montana fallback: every well from the Board of Oil and Gas Conservation's map service -> mt_raw/wells.json
(see arcgis_dump.py). Main Montana source is the GIS Wells.zip (std_mt.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from arcgis_dump import dump

URL = "https://gis.dnrc.mt.gov/arcgis/rest/services/Hosted/BOG_Wells/FeatureServer/1"

if __name__ == "__main__":
    dump(URL, (sys.argv[1:] or ["mt_raw/wells.json"])[0], 2000, "MT download")

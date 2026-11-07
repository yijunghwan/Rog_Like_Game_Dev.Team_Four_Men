"""Compatibility entry point for the current per-prop facility regression."""
from pathlib import Path
import sys,unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/"Scripts/MapDelivery"))
import test_facility_prop_depth_pie

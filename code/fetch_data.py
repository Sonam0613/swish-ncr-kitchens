"""Download the public inputs for the study into raw/.

Population: Meta Data for Good High Resolution Settlement Layer (HRSL, ~30 m), total and age 15-24,
read from the public AWS Open Data bucket.
Places and land use: Overture Maps Foundation, release 2026-12-16.0 (places theme + OSM-derived base theme).
"""
import rasterio, numpy as np, sys
from rasterio.windows import from_bounds

BBOX = (76.83, 28.38, 77.56, 28.90)  # lon_min, lat_min, lon_max, lat_max: Delhi, Gurugram, Noida, Ghaziabad, Faridabad
REL = "2026-12-16.0"

def pop():
    for layer in ["general", "youth_15_24"]:
        url = f"/vsicurl/https://dataforgood-fb-data.s3.amazonaws.com/hrsl-cogs/hrsl_{layer}/hrsl_{layer}-latest.vrt"
        with rasterio.open(url) as s:
            w = from_bounds(*BBOX, s.transform)
            a = s.read(1, window=w).astype("float32")
            a[~np.isfinite(a)] = 0; a[a < 0] = 0
            prof = s.profile.copy(); prof.update(driver="GTiff", height=a.shape[0], width=a.shape[1],
                transform=s.window_transform(w), dtype="float32", count=1, compress="deflate", nodata=0)
            prof.pop("blockxsize", None); prof.pop("blockysize", None); prof.pop("tiled", None)
            with rasterio.open(f"raw/hrsl_{layer}.tif", "w", **prof) as d:
                d.write(a, 1)
        print(layer, a.sum())

def fs():
    import pyarrow.fs as pafs, os
    proxy = os.environ.get("HTTPS_PROXY")  # only needed inside a proxied sandbox
    return pafs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=proxy or None)

def read(theme, typ, cols, extra=None, overlap=False):
    import pyarrow.dataset as ds, pyarrow.compute as pc
    x0, y0, x1, y1 = BBOX
    d = ds.dataset(f"overturemaps-us-west-2/release/{REL}/theme={theme}/type={typ}/", filesystem=fs(), format="parquet")
    b = lambda k: pc.field("bbox", k)
    if overlap:
        f = (b("xmin") < x1) & (b("xmax") > x0) & (b("ymin") < y1) & (b("ymax") > y0)
    else:
        f = (b("xmin") >= x0) & (b("xmin") <= x1) & (b("ymin") >= y0) & (b("ymin") <= y1)
    if extra is not None: f = f & extra
    return d.to_table(columns=cols, filter=f)

def places(_):
    import pyarrow.parquet as pq
    t = read("places", "place", ["id", "names", "taxonomy", "confidence", "geometry", "brand", "basic_category", "operating_status", "addresses"])
    pq.write_table(t, "raw/places.parquet"); print("places", t.num_rows)

def landuse(_):
    import pyarrow.parquet as pq, pyarrow.compute as pc
    t = read("base", "land_use", ["id", "names", "subtype", "class", "geometry"])
    pq.write_table(t, "raw/land_use.parquet"); print("land_use", t.num_rows)

def divisions(_):
    import pyarrow.parquet as pq, pyarrow.compute as pc
    t = read("divisions", "division_area", ["id", "names", "subtype", "class", "geometry", "country"],
             pc.field("subtype").isin(["region", "county", "locality", "localadmin", "macrocounty"]), overlap=True)
    pq.write_table(t, "raw/division_area.parquet"); print("areas", t.num_rows)
    t = read("divisions", "division", ["id", "names", "subtype", "geometry", "population"],
             pc.field("subtype").isin(["neighborhood", "microhood", "macrohood", "locality"]))
    pq.write_table(t, "raw/division_points.parquet"); print("points", t.num_rows)

con = lambda: None

if __name__ == "__main__":
    steps = sys.argv[1:] or ["pop", "places", "landuse", "divisions"]
    if "pop" in steps: pop()
    c = con() if set(steps) - {"pop"} else None
    if "places" in steps: places(c)
    if "landuse" in steps: landuse(c)
    if "divisions" in steps: divisions(c)

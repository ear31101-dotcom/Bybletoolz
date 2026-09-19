# Import Info

This folder contains documentation for importing commentary into Bybletoolz for use with the `Com` study mode. 

---

## Adding Your Own Sources

Any CSV or e-Sword `.cmtx` file can be imported. See [`CSV_IMPORT_GUIDE.md`](CSV_IMPORT_GUIDE.md) for how to structure CSV data.

```bash
byble import com "Import Info/Commentary Library (gitignore)/my_source.csv" "My Commentary"
byble import list
```

---

## Viewing Imported Commentary

```bash
byble Gen Com          # Book introduction
byble Gen 1 Com        # Full chapter notes
byble Gen 1:1 Com      # Single verse
byble Gen 1:1-5 Com    # Verse range
byble com              # Browse standalone articles across all sources
```

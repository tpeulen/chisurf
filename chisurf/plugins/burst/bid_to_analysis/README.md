# BID→Analysis

Turns burst lists of other programs (`.bid`, `.bst`, `.txt`: the first and the last photon of
each burst) into burst tables. The table, and the list it was made from, go into the container of
the measurement the list belongs to; the photon file is found by its name.

- Menu: **File → Data → BID→Analysis**. Help of the tool: `gui/help.md`.
- Script:

```python
from chisurf.plugins.burst.bid_to_analysis import convert_bid_file, convert_many

container = convert_bid_file("data/m000.bst")  # data/m000.pto
containers = convert_many(["data/a.bst", "data/b.bst"])
```

Without `windows` and `detectors` the table has one window over the whole micro time and one
detector per routing channel. `container_dir` names another folder for the container.

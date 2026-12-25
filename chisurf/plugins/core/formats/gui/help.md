# Formats

Reads files of other programs into the project. The window has two tools: **Curve import** for
curves without any description of how they were measured, and **Burst folder** for the results of
older burst-analysis programs. Files get here in two ways: drop them on the ChiSurf window, or pick
curves that are already in **Datasets**.

# Curve import

A text file with counts does not say what it is. The import asks once, for every curve: is it a
decay, an instrument response, a correlation curve? Which detector channel recorded it? Which sample
is it? The answers are stored with the curves in one file, a *curve set* (`.curves.pto`), so that
later tools can pair a sample with its IRF and VV with VH without asking again.

## In four steps

1. **Setup** – choose the **Detector setup** the curves were measured with. No setup yet? Define one
   in *File → Setup → Settings → Channel Definition*, or read a Paris/Margarita `info.txt` with
   **Read setup from info file**.
2. **Files** – drop the files. If a file is cut the wrong way, choose the **Layout** and press
   **Cut again with this layout**. Enter the **Bin width** (ns for decays) if the file has no time
   axis.
3. **Table** – one row per curve. Set *What it is*, *Channel*, *Role* and *Sample*; untick *Use* for a
   curve you do not need. The *Check* column says `ok` and the polarisation, or what is missing.
4. **Write curve set** – writes the file and adds it to **Datasets**. An existing file is never
   replaced.

## Layouts

| Layout | The file holds |
|---|---|
| auto | A ChiSurf VV/VH file if its footer names the channels, otherwise `columns` |
| columns | Numbers in columns. A first column that only rises is the x axis; every other column is one curve |
| halves | One column of counts: first half VV, second half VH (Paris/Margarita) |
| chisurf_vv_vh | A ChiSurf VV/VH file; its footer names the channels |

`halves` cannot be recognised from the numbers, so it has to be chosen by hand.

## Channels and polarisation

The polarisation is not typed in: it follows from the channel. In a detector with several channels
the first, third, … are parallel (VV) and the second, fourth, … perpendicular (VH); a detector with
one channel has no polarisation (VM). If a file states a polarisation that contradicts the
channel, the row is refused. A decay needs one channel, an anisotropy curve two, a correlation one or
two, a spectrum none.

# Burst folder

Turns a folder of an older burst-analysis program (`bi4_bur`, `bg4`, `br4`, `BIDs`, `Info`, `.mti`)
into one measurement file per TTTR file. Drop the folder on the ChiSurf window; the **Guide** and
**Help** buttons of that tab explain the steps.

# Scripts

```bash
csc chisurf-formats list
csc chisurf-formats slices decay.dat --layout halves
csc chisurf-formats burst-folders scan path/to/burstwise_folder
```

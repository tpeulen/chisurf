# ⇄ .pto

Pack photon files of an instrument into a container (`.pto`), or get the original files out of a container.

## What goes in

Photon files, or a photon stream of a container, picked in the [Input table](chisurf:tool/tttr_to_pto#workspace_input_rows). [Load example](chisurf:example/tttr_to_pto) makes one.

## Steps

1. Pick the files and press **Use selected**. What you pick decides the direction:
   - a file of the instrument (`.ptu`, `.spc`, `.ht3`, …) is packed into a container beside it,
   - a stream of a container is unpacked into the files it was made from and the results it holds.
2. Read the [table](chisurf:tool/tttr_to_pto#conversion_table).

Files picked together become **one** container, in the order of their names, because a measurement stored in several files is one recording. Convert different measurements one after the other. The `.set` file of a Becker & Hickl measurement is taken along with its `.spc`; alone it is refused.

## Results

One row for each conversion, with its files and its state. **Verified** means that the photons in the container, or the unpacked files, were compared with the original by checksum and are identical. The source is never changed or deleted. [Clear history](chisurf:tool/tttr_to_pto#clear_history) empties the list and deletes no file.

## Problems

- *Failed* or *Rejected*: the reason is in the column **Result**.
- Not enough room: the container is about as large as the files.

## Learn more

- Theory: [File tools: operations on the container, not the measurement](docs/concepts/file_tools.md)
- Guide: [Handling TTTR files](docs/guides/12_handling_tttr_files.md)

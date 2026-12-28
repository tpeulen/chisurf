# TTTR Inspector

Read the header of a photon file (TTTR), look at its first photons, correct wrong header entries and save a corrected copy.

## What goes in

One photon file or one photon stream of a container, from the **Input** table. [Load example](chisurf:example/tttr_header_edit) writes a small PTU file and reads it.

## Steps

1. Pick a file in the [Input table](chisurf:tool/tttr_header_edit#workspace_input_rows) and press **Use selected**.
2. **Photons** lists the first events: routing channel, macro time, micro time.
3. **Header tags** lists the entries of the header. Edit name, type, value or index in the table, remove a row, or press [Add](chisurf:tool/tttr_header_edit#add).
4. Press [Save as PTU](chisurf:tool/tttr_header_edit#save) and choose a new file name.

## Results

The copy holds all photons unchanged and the edited header. Files of other formats are saved as PTU, because they cannot hold free header entries. The original file is never overwritten.

| Type | How to enter the value |
|---|---|
| Float8 | A number. PTU stores times in **seconds**: 25 ns is 2.5e-8. |
| Float8Array | A list, for example [1.0, 2.0] |
| Bool | true or false, 1 or 0 |
| DateTime | The day number of the PTU format |

The index -1 marks an entry that is not part of a list. Entries of an unknown type are kept as they are.

## Problems

- An invalid entry stays in the table, marked, and blocks saving until it is corrected. **JSON** shows the last valid header.
- The resolution of macro and micro time are header entries too. A wrong value scales every lifetime and every diffusion time of all later analyses. Change them only if you know that the instrument wrote them wrongly.

## Learn more

- Theory: [File tools: operations on the container, not the measurement](docs/concepts/file_tools.md)
- Guide: [Handling TTTR files](docs/guides/12_handling_tttr_files.md)

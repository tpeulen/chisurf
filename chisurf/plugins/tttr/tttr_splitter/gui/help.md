# Split/Convert

Convert a photon file (TTTR) to another format, or cut it into parts with a fixed number of photons.

## What goes in

One photon file or one photon stream of a container, from the **Input** table. [Load example](chisurf:example/tttr_splitter) makes a short one.

## Steps

1. Pick the file in the [Input table](chisurf:tool/tttr_splitter#input) and press **Use selected**.
2. Choose the [output folder](chisurf:tool/tttr_splitter#output).
3. Choose **Input format** (**Auto** reads it from the file) and **Output format**.
4. To cut the file, tick [Split into files](chisurf:tool/tttr_splitter#split) and set **Photons per file [k]** in thousands of photons. Untick it for one output file.
5. **Micro time binning** joins neighbouring micro-time channels: 2 halves their number. If the output format holds fewer channels than the input, more are joined.
6. Press [Convert / Split](chisurf:tool/tttr_splitter#run).

For many files with the same settings, pick them in the **Batch** panel, press **Use selected** and then **Start batch**.

## Results

The files are in the output folder and in the Datasets, under the file they come from. With **Reset macro times** the clock of each part starts at zero; without it, the parts keep the time of the whole measurement, which you need to join them again.

## Problems

- **Keep original** protects the source file. The stream of a container is never removed from it, whatever is set here.
- Not every format can hold everything: some have no micro times or no markers, some have fewer micro-time channels. The message after the conversion says what was left out or joined. Open the result in the [Photon Table](chisurf:tool/photon_table) and compare the number of photons.
- Splitting cuts a burst at the border of two parts. Search bursts in the whole file.

## Learn more

- Theory: [File tools: operations on the container, not the measurement](docs/concepts/file_tools.md)
- Guide: [Handling TTTR files](docs/guides/12_handling_tttr_files.md)

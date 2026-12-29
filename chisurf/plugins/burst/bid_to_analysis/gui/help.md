# BID→Analysis

Turn a list of bursts from another program into a burst table that the burst tools of ChiSurf can use.

## What goes in

- Photon files (TTTR) from the **Input** section.
- For each one a burst list with the same name beside it: `m000.spc` takes `m000.bid`, `m000.bst` or `m000.txt`. It has two columns of whole numbers, the first and the last photon of each burst, both included.

[Load example](chisurf:example/bid_to_analysis) makes a simulated measurement with six bursts and its list.

## Steps

1. Define detectors and excitation windows in **Detector setup**. The number of photons per detector is counted with them.
2. Pick the photon files and press **Use selected**. A file without a list is named and left out.
3. Press [Process](chisurf:tool/bid_to_analysis#process). **Cancel** finishes the current file and stops the rest.

## Results

The container of the measurement in the project gets a table `bursts` with one row for each line of the list; the original list is kept beside it. The bursts appear under the photon file in the Datasets. Photon files and lists are not changed.

In the example, each of the six bursts has exactly *last − first + 1* photons. Check this for one burst of your own file: a difference of one means that the other program does not count the last photon.

## Problems

- Zero photons in one detector: the setup names another routing channel than the file.
- To write the folders and files that older programs read, use [Burst folder export](chisurf:tool/burst_folder_export).

## Learn more

- Introduction: [Introduction to single-molecule burst analysis](docs/getting_started/intro_bursts.md)
- Theory: [Single-molecule FRET: burst analysis (E, S, corrections)](docs/concepts/smfret_bursts.md)
- Guide: [Exporting burst data](docs/guides/34_exporting_burst_data.md)
- Guide: [Intensity traces and file tools](docs/guides/74_intensity_traces_and_file_tools.md)
